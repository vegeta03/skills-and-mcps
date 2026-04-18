#!/usr/bin/env python3
"""Run trigger evaluation for a skill description.

This script is host-neutral. It can either:
1. execute a user-provided adapter command that reports whether the skill
   triggered for each query, or
2. score a pre-recorded observations file.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parent.parent))
    from scripts.utils import parse_skill_md
else:
    from scripts.utils import parse_skill_md


def find_project_root(start: Path | None = None) -> Path:
    """Find a reasonable project root using common repository markers."""
    current = (start or Path.cwd()).resolve()
    for parent in [current, *current.parents]:
        if any((parent / marker).exists() for marker in (".git", ".agents", ".cursor", ".github", ".codex")):
            return parent
    return current


def _parse_adapter_output(stdout: str) -> bool:
    text = stdout.strip()
    if not text:
        raise ValueError("adapter command produced no output")

    try:
        payload = json.loads(text)
        if isinstance(payload, dict) and isinstance(payload.get("triggered"), bool):
            return payload["triggered"]
    except json.JSONDecodeError:
        pass

    normalized = text.upper()
    if normalized in {"TRIGGERED", "TRUE", "YES", "1"}:
        return True
    if normalized in {"NOT_TRIGGERED", "FALSE", "NO", "0"}:
        return False
    raise ValueError("adapter output must be JSON with a boolean `triggered` field or plain TRIGGERED/NOT_TRIGGERED text")


def run_single_query(
    query: str,
    skill_name: str,
    skill_path: str,
    skill_description: str,
    timeout: int,
    project_root: str,
    executor_command: str,
    model: str | None = None,
) -> bool:
    """Run one query through an external adapter command."""
    env = os.environ.copy()
    env.update(
        {
            "QUERY": query,
            "SKILL_NAME": skill_name,
            "SKILL_PATH": skill_path,
            "SKILL_DESCRIPTION": skill_description,
            "MODEL_HINT": model or "",
        }
    )

    result = subprocess.run(
        executor_command,
        shell=True,
        capture_output=True,
        text=True,
        cwd=project_root,
        env=env,
        timeout=timeout,
    )
    if result.returncode != 0:
        raise RuntimeError(f"adapter command exited {result.returncode}: {result.stderr.strip()}")
    return _parse_adapter_output(result.stdout)


def _load_observations(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        observations = raw.get("observations")
    else:
        observations = raw
    if not isinstance(observations, list):
        raise ValueError("observations file must be a list or an object with an `observations` list")
    return observations


def score_observations(
    eval_set: list[dict[str, Any]],
    observations_path: Path,
    skill_name: str,
    description: str,
    trigger_threshold: float,
) -> dict[str, Any]:
    """Score a pre-recorded observations file against the eval set."""
    observations = _load_observations(observations_path)
    query_triggers: dict[str, list[bool]] = {}
    for item in observations:
        if not isinstance(item, dict):
            raise ValueError("each observation must be an object")
        query = item.get("query")
        triggered = item.get("triggered")
        if not isinstance(query, str) or not isinstance(triggered, bool):
            raise ValueError("each observation must include string `query` and boolean `triggered`")
        query_triggers.setdefault(query, []).append(triggered)

    return _build_result_summary(eval_set, query_triggers, skill_name, description, trigger_threshold)


def _build_result_summary(
    eval_set: list[dict[str, Any]],
    query_triggers: dict[str, list[bool]],
    skill_name: str,
    description: str,
    trigger_threshold: float,
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    for item in eval_set:
        query = item["query"]
        triggers = query_triggers.get(query, [])
        trigger_rate = (sum(triggers) / len(triggers)) if triggers else 0.0
        should_trigger = bool(item["should_trigger"])
        did_pass = trigger_rate >= trigger_threshold if should_trigger else trigger_rate < trigger_threshold
        results.append(
            {
                "query": query,
                "should_trigger": should_trigger,
                "trigger_rate": trigger_rate,
                "triggers": sum(triggers),
                "runs": len(triggers),
                "pass": did_pass,
            }
        )

    passed = sum(1 for result in results if result["pass"])
    total = len(results)
    return {
        "skill_name": skill_name,
        "description": description,
        "results": results,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": total - passed,
        },
    }


def run_eval(
    eval_set: list[dict[str, Any]],
    skill_name: str,
    skill_path: Path,
    description: str,
    num_workers: int,
    timeout: int,
    project_root: Path,
    executor_command: str,
    runs_per_query: int = 1,
    trigger_threshold: float = 0.5,
    model: str | None = None,
) -> dict[str, Any]:
    """Run trigger evaluation through a host-specific adapter command."""
    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        future_to_query: dict[Any, str] = {}
        for item in eval_set:
            for _ in range(runs_per_query):
                future = executor.submit(
                    run_single_query,
                    item["query"],
                    skill_name,
                    str(skill_path.resolve()),
                    description,
                    timeout,
                    str(project_root),
                    executor_command,
                    model,
                )
                future_to_query[future] = item["query"]

        query_triggers: dict[str, list[bool]] = {}
        for future in as_completed(future_to_query):
            query = future_to_query[future]
            query_triggers.setdefault(query, [])
            try:
                query_triggers[query].append(bool(future.result()))
            except Exception as exc:
                print(f"Warning: query failed for {query!r}: {exc}", file=sys.stderr)
                query_triggers[query].append(False)

    return _build_result_summary(eval_set, query_triggers, skill_name, description, trigger_threshold)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run trigger evaluation for a skill description")
    parser.add_argument("--eval-set", required=True, help="Path to eval set JSON file")
    parser.add_argument("--skill-path", required=True, help="Path to skill directory")
    parser.add_argument("--description", default=None, help="Override description to test")
    parser.add_argument("--num-workers", type=int, default=10, help="Number of parallel workers")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout per query in seconds")
    parser.add_argument("--runs-per-query", type=int, default=3, help="Number of runs per query")
    parser.add_argument("--trigger-threshold", type=float, default=0.5, help="Trigger rate threshold")
    parser.add_argument("--model", default=None, help="Optional model hint forwarded to the adapter command")
    parser.add_argument("--executor-command", help="Shell command that prints whether the skill triggered for the current query")
    parser.add_argument("--observations", help="Path to a JSON file with recorded trigger observations")
    parser.add_argument("--verbose", action="store_true", help="Print progress to stderr")
    args = parser.parse_args()

    if bool(args.executor_command) == bool(args.observations):
        print("Error: provide exactly one of --executor-command or --observations", file=sys.stderr)
        sys.exit(1)

    eval_set = json.loads(Path(args.eval_set).read_text(encoding="utf-8"))
    skill_path = Path(args.skill_path)
    if not (skill_path / "SKILL.md").exists():
        print(f"Error: No SKILL.md found at {skill_path}", file=sys.stderr)
        sys.exit(1)

    name, original_description, _ = parse_skill_md(skill_path)
    description = args.description or original_description
    project_root = find_project_root(skill_path.resolve())

    if args.verbose:
        print(f"Evaluating description: {description}", file=sys.stderr)

    if args.observations:
        output = score_observations(
            eval_set=eval_set,
            observations_path=Path(args.observations),
            skill_name=name,
            description=description,
            trigger_threshold=args.trigger_threshold,
        )
    else:
        output = run_eval(
            eval_set=eval_set,
            skill_name=name,
            skill_path=skill_path,
            description=description,
            num_workers=args.num_workers,
            timeout=args.timeout,
            project_root=project_root,
            executor_command=args.executor_command,
            runs_per_query=args.runs_per_query,
            trigger_threshold=args.trigger_threshold,
            model=args.model,
        )

    if args.verbose:
        summary = output["summary"]
        print(f"Results: {summary['passed']}/{summary['total']} passed", file=sys.stderr)
        for result in output["results"]:
            status = "PASS" if result["pass"] else "FAIL"
            rate_str = f"{result['triggers']}/{result['runs']}"
            print(f"  [{status}] rate={rate_str} expected={result['should_trigger']}: {result['query'][:70]}", file=sys.stderr)

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
