"""Provider-neutral scorer for MCP server evaluation runs.

The evaluation questions live in an XML file. The actual task execution can come
from any agent host, model provider, or human-curated benchmark runner, as long
as the captured results are exported as JSON in the format documented in
`reference/evaluation.md`.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class EvaluationTask:
    question: str
    answer: str


@dataclass
class CapturedTaskResult:
    question: str | None
    actual: str | None
    summary: str | None
    feedback: str | None
    total_duration: float | None
    tool_calls: dict[str, dict[str, Any]]
    num_tool_calls: int


def parse_evaluation_file(file_path: Path) -> list[EvaluationTask]:
    """Parse an XML evaluation file into question/answer pairs."""
    try:
        tree = ET.parse(file_path)
    except Exception as exc:
        raise ValueError(f"Unable to parse evaluation XML: {exc}") from exc

    tasks: list[EvaluationTask] = []
    for qa_pair in tree.getroot().findall(".//qa_pair"):
        question_elem = qa_pair.find("question")
        answer_elem = qa_pair.find("answer")
        if question_elem is None or answer_elem is None:
            continue
        tasks.append(
            EvaluationTask(
                question=(question_elem.text or "").strip(),
                answer=(answer_elem.text or "").strip(),
            )
        )
    return tasks


def _stringify_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip()
    return json.dumps(value, ensure_ascii=True)


def _normalize_tool_calls(raw_tool_calls: Any) -> tuple[dict[str, dict[str, Any]], int]:
    if not raw_tool_calls:
        return {}, 0
    if not isinstance(raw_tool_calls, dict):
        raise ValueError("tool_calls must be an object mapping tool names to counts or metrics")

    normalized: dict[str, dict[str, Any]] = {}
    total = 0
    for tool_name, metrics in raw_tool_calls.items():
        if isinstance(metrics, int):
            count = metrics
            durations: list[float] = []
        elif isinstance(metrics, dict):
            count = int(metrics.get("count", 0))
            raw_durations = metrics.get("durations", [])
            if isinstance(raw_durations, list):
                durations = [float(value) for value in raw_durations]
            else:
                durations = []
        else:
            raise ValueError(f"Unsupported tool_calls entry for {tool_name!r}")

        normalized[str(tool_name)] = {"count": count, "durations": durations}
        total += count

    return normalized, total


def load_results(path: Path) -> list[CapturedTaskResult]:
    """Load captured task results from JSON."""
    raw_data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw_data, dict):
        raw_tasks = raw_data.get("tasks")
    else:
        raw_tasks = raw_data

    if not isinstance(raw_tasks, list):
        raise ValueError("Results JSON must be a list or an object with a 'tasks' list")

    results: list[CapturedTaskResult] = []
    for item in raw_tasks:
        if not isinstance(item, dict):
            raise ValueError("Each task result must be an object")

        tool_calls, num_tool_calls = _normalize_tool_calls(item.get("tool_calls"))
        duration_value = item.get("total_duration", item.get("duration_seconds"))
        total_duration = float(duration_value) if duration_value is not None else None

        results.append(
            CapturedTaskResult(
                question=_stringify_value(item.get("question")),
                actual=_stringify_value(item.get("actual", item.get("response"))),
                summary=_stringify_value(item.get("summary")),
                feedback=_stringify_value(item.get("feedback")),
                total_duration=total_duration,
                tool_calls=tool_calls,
                num_tool_calls=num_tool_calls,
            )
        )

    return results


def pair_tasks(
    evaluations: list[EvaluationTask],
    results: list[CapturedTaskResult],
) -> list[tuple[EvaluationTask, CapturedTaskResult]]:
    """Pair evaluation questions with captured results by question, or by index if needed."""
    if len(results) == len(evaluations) and all(result.question for result in results):
        by_question = {result.question: result for result in results if result.question}
        if len(by_question) == len(results):
            try:
                return [(evaluation, by_question[evaluation.question]) for evaluation in evaluations]
            except KeyError:
                pass

    if len(results) != len(evaluations):
        raise ValueError(
            "Result count does not match evaluation count and question-based matching failed. "
            f"Expected {len(evaluations)} tasks, got {len(results)}."
        )

    return list(zip(evaluations, results))


REPORT_HEADER = """
# Evaluation Report

## Summary

- **Accuracy**: {correct}/{total} ({accuracy:.1f}%)
- **Average Task Duration**: {average_duration_s:.2f}s
- **Average Tool Calls per Task**: {average_tool_calls:.2f}
- **Total Tool Calls**: {total_tool_calls}

---
"""

TASK_TEMPLATE = """
### Task {task_num}

**Question**: {question}
**Ground Truth Answer**: `{expected_answer}`
**Actual Answer**: `{actual_answer}`
**Correct**: {correct_indicator}
**Duration**: {total_duration}
**Tool Calls**: {tool_calls}

**Summary**
{summary}

**Feedback**
{feedback}

---
"""


def build_report(paired_results: list[tuple[EvaluationTask, CapturedTaskResult]]) -> str:
    """Render a markdown evaluation report."""
    scored = []
    for evaluation, result in paired_results:
        is_correct = int((result.actual or "") == evaluation.answer)
        scored.append((evaluation, result, is_correct))

    total = len(scored)
    correct = sum(item[2] for item in scored)
    accuracy = (correct / total) * 100 if total else 0.0

    durations = [result.total_duration for _, result, _ in scored if result.total_duration is not None]
    average_duration_s = sum(durations) / len(durations) if durations else 0.0
    average_tool_calls = (sum(result.num_tool_calls for _, result, _ in scored) / total) if total else 0.0
    total_tool_calls = sum(result.num_tool_calls for _, result, _ in scored)

    report = REPORT_HEADER.format(
        correct=correct,
        total=total,
        accuracy=accuracy,
        average_duration_s=average_duration_s,
        average_tool_calls=average_tool_calls,
        total_tool_calls=total_tool_calls,
    )

    for index, (evaluation, result, is_correct) in enumerate(scored, start=1):
        duration_text = f"{result.total_duration:.2f}s" if result.total_duration is not None else "N/A"
        report += TASK_TEMPLATE.format(
            task_num=index,
            question=evaluation.question,
            expected_answer=evaluation.answer,
            actual_answer=result.actual or "N/A",
            correct_indicator="✅" if is_correct else "❌",
            total_duration=duration_text,
            tool_calls=json.dumps(result.tool_calls, indent=2) if result.tool_calls else "{}",
            summary=result.summary or "N/A",
            feedback=result.feedback or "N/A",
        )

    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score captured MCP evaluation results against an XML benchmark",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  uv run python scripts/evaluation.py evaluation.xml --results results.json
  uv run python scripts/evaluation.py evaluation.xml --results results.json --output report.md
        """,
    )
    parser.add_argument("eval_file", type=Path, help="Path to the evaluation XML file")
    parser.add_argument("--results", required=True, type=Path, help="Path to the captured task results JSON")
    parser.add_argument("-o", "--output", type=Path, help="Output file for the markdown report")
    args = parser.parse_args()

    if not args.eval_file.exists():
        print(f"Error: Evaluation file not found: {args.eval_file}", file=sys.stderr)
        sys.exit(1)
    if not args.results.exists():
        print(f"Error: Results file not found: {args.results}", file=sys.stderr)
        sys.exit(1)

    try:
        evaluations = parse_evaluation_file(args.eval_file)
        results = load_results(args.results)
        paired = pair_tasks(evaluations, results)
        report = build_report(paired)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.output:
        args.output.write_text(report, encoding="utf-8")
        print(f"Report saved to {args.output}")
    else:
        print(report)


if __name__ == "__main__":
    main()
