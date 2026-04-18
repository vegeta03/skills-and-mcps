#!/usr/bin/env python3
"""Improve a skill description based on trigger-eval results.

This script supports two strategies:
- a host-neutral external improver command
- a built-in heuristic fallback that works without any model-specific CLI
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parent.parent))
    from scripts.utils import parse_skill_md
else:
    from scripts.utils import parse_skill_md

STOPWORDS = {
    "a",
    "about",
    "after",
    "all",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "build",
    "create",
    "do",
    "file",
    "for",
    "from",
    "help",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "make",
    "need",
    "of",
    "on",
    "or",
    "please",
    "project",
    "request",
    "skill",
    "task",
    "that",
    "the",
    "this",
    "to",
    "use",
    "user",
    "using",
    "want",
    "with",
    "work",
}


def _extract_description(text: str) -> str:
    match = re.search(r"<new_description>(.*?)</new_description>", text, re.DOTALL)
    if match:
        return match.group(1).strip().strip('"')

    stripped = text.strip()
    try:
        payload = json.loads(stripped)
        if isinstance(payload, dict) and isinstance(payload.get("description"), str):
            return payload["description"].strip()
    except json.JSONDecodeError:
        pass

    return stripped.strip('"')


def _truncate_description(description: str, limit: int = 1024) -> str:
    value = " ".join(description.split())
    if len(value) <= limit:
        return value
    truncated = value[: limit - 3].rstrip(" ,;:")
    return f"{truncated}..."


def _tokenize_queries(queries: list[str]) -> list[str]:
    tokens: list[str] = []
    for query in queries:
        for token in re.findall(r"[a-z0-9][a-z0-9_-]{2,}", query.lower()):
            if token not in STOPWORDS:
                tokens.append(token)
    return tokens


def _top_terms(queries: list[str], limit: int) -> list[str]:
    counts = Counter(_tokenize_queries(queries))
    return [term for term, _ in counts.most_common(limit)]


def _call_external_improver(prompt: str, improver_command: str, model: str | None, timeout: int = 300) -> str:
    env = os.environ.copy()
    env["MODEL_HINT"] = model or ""
    result = subprocess.run(
        improver_command,
        input=prompt,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        shell=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"improver command exited {result.returncode}\nstderr: {result.stderr}")
    return result.stdout


def _build_prompt(
    skill_name: str,
    skill_content: str,
    current_description: str,
    eval_results: dict[str, Any],
    history: list[dict[str, Any]],
) -> str:
    failed_triggers = [result for result in eval_results["results"] if result["should_trigger"] and not result["pass"]]
    false_triggers = [result for result in eval_results["results"] if not result["should_trigger"] and not result["pass"]]
    train_score = f"{eval_results['summary']['passed']}/{eval_results['summary']['total']}"

    prompt = f"""You are improving an Agent Skills description for the skill "{skill_name}".

The description is the primary trigger signal used by skills-compatible coding tools. It should clearly communicate when the skill should be used, without turning into a huge keyword list or overfitting to the exact eval prompts.

Current description:
<current_description>
{current_description}
</current_description>

Current score: {train_score}
"""

    if failed_triggers:
        prompt += "\nFAILED TO TRIGGER (should have triggered):\n"
        for result in failed_triggers:
            prompt += f'  - "{result["query"]}" ({result["triggers"]}/{result["runs"]})\n'

    if false_triggers:
        prompt += "\nFALSE TRIGGERS (should not have triggered):\n"
        for result in false_triggers:
            prompt += f'  - "{result["query"]}" ({result["triggers"]}/{result["runs"]})\n'

    if history:
        prompt += "\nPrevious attempts:\n"
        for item in history:
            prompt += f'- "{item["description"]}" -> {item.get("train_passed", item.get("passed", 0))}/{item.get("train_total", item.get("total", 0))}\n'

    prompt += f"""

Skill content for context:
<skill_content>
{skill_content}
</skill_content>

Write a stronger description that:
- stays under 1024 characters
- focuses on user intent rather than implementation details
- is distinctive enough to trigger when appropriate
- also avoids obvious false positives

Respond with only the new description inside <new_description> tags.
"""
    return prompt


def _heuristic_description(
    current_description: str,
    eval_results: dict[str, Any],
    history: list[dict[str, Any]],
) -> str:
    failed_queries = [result["query"] for result in eval_results["results"] if result["should_trigger"] and not result["pass"]]
    false_queries = [result["query"] for result in eval_results["results"] if not result["should_trigger"] and not result["pass"]]
    positive_terms = _top_terms(failed_queries, limit=6)
    negative_terms = _top_terms(false_queries, limit=4)

    parts = [current_description.rstrip(".")]
    if positive_terms:
        parts.append("Use it especially for requests involving " + ", ".join(positive_terms) + ".")
    if negative_terms:
        parts.append("Avoid using it for requests focused only on " + ", ".join(negative_terms) + " unless the same workflow is clearly required.")

    candidate = " ".join(parts)
    previous_descriptions = {item["description"] for item in history if "description" in item}
    if candidate in previous_descriptions and positive_terms:
        candidate = (
            f"{current_description.rstrip('.')} "
            f"Prefer it when the user intent overlaps with {', '.join(positive_terms[:4])}. "
            + (
                f"Skip it for isolated requests about {', '.join(negative_terms[:3])}."
                if negative_terms
                else ""
            )
        )

    return _truncate_description(candidate)


def improve_description(
    skill_name: str,
    skill_content: str,
    current_description: str,
    eval_results: dict[str, Any],
    history: list[dict[str, Any]],
    model: str | None = None,
    improver_command: str | None = None,
    log_dir: Path | None = None,
    iteration: int | None = None,
) -> str:
    """Generate a revised description using an external adapter or local heuristics."""
    prompt = _build_prompt(skill_name, skill_content, current_description, eval_results, history)

    if improver_command:
        response = _call_external_improver(prompt, improver_command, model)
        description = _truncate_description(_extract_description(response))
        mode = "external"
    else:
        response = None
        description = _heuristic_description(current_description, eval_results, history)
        mode = "heuristic"

    transcript: dict[str, Any] = {
        "iteration": iteration,
        "mode": mode,
        "prompt": prompt,
        "response": response,
        "final_description": description,
        "char_count": len(description),
    }

    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / f"improve_iter_{iteration or 'unknown'}.json"
        log_file.write_text(json.dumps(transcript, indent=2), encoding="utf-8")

    return description


def main() -> None:
    parser = argparse.ArgumentParser(description="Improve a skill description based on eval results")
    parser.add_argument("--eval-results", required=True, help="Path to eval results JSON (from run_eval.py)")
    parser.add_argument("--skill-path", required=True, help="Path to skill directory")
    parser.add_argument("--history", default=None, help="Path to history JSON (previous attempts)")
    parser.add_argument("--model", default=None, help="Optional model hint for an external improver")
    parser.add_argument("--improver-command", default=None, help="Optional shell command that returns the revised description")
    parser.add_argument("--verbose", action="store_true", help="Print progress to stderr")
    args = parser.parse_args()

    skill_path = Path(args.skill_path)
    if not (skill_path / "SKILL.md").exists():
        print(f"Error: No SKILL.md found at {skill_path}", file=sys.stderr)
        sys.exit(1)

    eval_results = json.loads(Path(args.eval_results).read_text(encoding="utf-8"))
    history: list[dict[str, Any]] = []
    if args.history:
        history = json.loads(Path(args.history).read_text(encoding="utf-8"))

    name, _, content = parse_skill_md(skill_path)
    current_description = eval_results["description"]

    if args.verbose:
        print(f"Current: {current_description}", file=sys.stderr)
        print(f"Score: {eval_results['summary']['passed']}/{eval_results['summary']['total']}", file=sys.stderr)

    new_description = improve_description(
        skill_name=name,
        skill_content=content,
        current_description=current_description,
        eval_results=eval_results,
        history=history,
        model=args.model,
        improver_command=args.improver_command,
    )

    if args.verbose:
        print(f"Improved: {new_description}", file=sys.stderr)

    output = {
        "description": new_description,
        "history": history
        + [
            {
                "description": current_description,
                "passed": eval_results["summary"]["passed"],
                "failed": eval_results["summary"]["failed"],
                "total": eval_results["summary"]["total"],
                "results": eval_results["results"],
            }
        ],
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
