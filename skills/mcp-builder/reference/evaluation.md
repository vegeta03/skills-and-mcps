# MCP Server Evaluation Guide

## Overview

Use evaluations to measure how well an agent can solve realistic tasks with your MCP server, not just whether the server exposes lots of tools. Good evaluations test discoverability, schema design, response quality, pagination, and the practical usefulness of your tools.

## Quick Requirements

- Create **10** human-readable questions.
- Questions must be **independent**, **read-only**, and **non-destructive**.
- Each question should require multiple tool calls or steps.
- Each answer must be a **single, stable, string-verifiable value**.

Evaluation files use XML:

```xml
<evaluation>
  <qa_pair>
    <question>Your question here</question>
    <answer>Single verifiable answer</answer>
  </qa_pair>
</evaluation>
```

## What Good Questions Look Like

Good questions are:
- realistic
- stable over time
- hard to solve with naive keyword search
- specific enough to have exactly one answer
- demanding enough to expose weak tool descriptions or poor pagination

Prefer questions that require:
- multiple searches or filters
- paging through historical data
- joining information across multiple tool calls
- choosing between related tools

Avoid questions that:
- depend on live mutable state
- require write operations
- return lists or complex structures
- can be answered by one obvious exact-match query

## Answer Rules

Answers should be:
- directly comparable as strings
- mostly human-readable
- stable over time
- clearly constrained by the question format

Examples of good answer types:
- usernames
- repository names
- timestamps with an explicit format
- counts
- booleans
- multiple-choice letters

## Recommended Workflow

### 1. Inspect documentation

- Read the API docs and the MCP server's exposed tool metadata.
- Do not start by reading the implementation code.
- Understand the server surface before inventing tasks.

### 2. Explore content with read-only calls

- Use only non-destructive operations.
- Keep exploration incremental and targeted.
- Use pagination and explicit limits whenever possible.

### 3. Draft the XML

Write 10 tasks with:
- one `<question>`
- one `<answer>`

### 4. Verify every answer yourself

- Solve each question using the MCP server.
- Replace wrong answers before running comparative evaluations.
- Remove any question that quietly requires writes or unstable state.

## Example Questions

### Good

```xml
<qa_pair>
  <question>Find the repository archived in Q3 2023 that previously had the most forks in the organization. What was its primary language?</question>
  <answer>Python</answer>
</qa_pair>
```

Why it works:
- requires multiple tool calls
- depends on historical, stable data
- returns one verifiable value

### Poor

```xml
<qa_pair>
  <question>How many open issues are currently assigned to engineering?</question>
  <answer>47</answer>
</qa_pair>
```

Why it fails:
- the answer changes over time
- it measures current state, not stable historical data

## Scoring Captured Results

The bundled script is a **provider-neutral scorer**. It does not call any specific model API. Instead, you:

1. create the XML evaluation file
2. run the questions with any compatible agent host or benchmark harness
3. capture the results as JSON
4. score them with `scripts/evaluation.py`

### Install Dependencies

```bash
uv pip install -r scripts/requirements.txt
```

### Results JSON Format

Provide either a top-level list or an object with a `tasks` list.

Each task should include:
- `question`
- `actual`
- optional `summary`
- optional `feedback`
- optional `total_duration`
- optional `tool_calls`

Example:

```json
{
  "tasks": [
    {
      "question": "Find the repository archived in Q3 2023 that previously had the most forks in the organization. What was its primary language?",
      "actual": "Python",
      "summary": "Used list and detail tools to identify archived repositories, compared historical fork counts, then fetched the winning repository metadata.",
      "feedback": "The listing tool needs a clearer sort option for historical rankings.",
      "total_duration": 12.8,
      "tool_calls": {
        "list_repositories": {"count": 3, "durations": [0.4, 0.5, 0.4]},
        "get_repository": 1
      }
    }
  ]
}
```

### Run the Scorer

```bash
uv run python scripts/evaluation.py my_evaluation.xml --results results.json
```

Write the markdown report to a file:

```bash
uv run python scripts/evaluation.py my_evaluation.xml --results results.json --output evaluation_report.md
```

## Report Contents

The generated report includes:
- overall accuracy
- average duration
- average tool calls per task
- a per-task breakdown with expected answer, actual answer, summary, and tool feedback

## Troubleshooting

### Result pairing fails

- Ensure each result includes the exact `question` string from the XML.
- If you omit questions from the results file, the scorer falls back to list order, so counts must match exactly.

### Accuracy is low

Review whether the issue comes from:
- vague tool descriptions
- overly broad responses
- missing pagination or filtering
- weak error messages
- evaluation questions that are too ambiguous

### Metrics are noisy

If durations or tool counts are inconsistent:
- keep your capture format consistent across runs
- use the same host and model configuration for comparisons
- avoid mixing manual and automated task results in one report