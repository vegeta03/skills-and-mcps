---
name: skill-creator
description: Create, refine, benchmark, and package Agent Skills. Use when the user wants to build a skill from scratch, improve an existing skill, compare versions, run review loops, or optimize a skill description for better triggering in skills-compatible coding tools.
---

# Skill Creator

Create and improve Agent Skills through a repeatable loop: clarify the workflow, draft the skill, test realistic prompts, review outputs, tighten the instructions, and repeat until the results are solid.

## Communicating With the User

Users will vary widely in comfort with tooling and jargon.

- Use plain language by default.
- Briefly explain terms like `benchmark`, `assertion`, or `JSON` when the user may not know them.
- Keep the process collaborative: show examples, explain what will happen next, and ask for sign-off before expensive evaluation loops.

## Core Loop

1. Capture the skill's intent.
2. Draft or revise the skill.
3. Create realistic eval prompts.
4. Run test cases with and without the skill when possible.
5. Grade outputs and show them to the user.
6. Improve the skill based on transcripts, outputs, and feedback.
7. Repeat until the user is happy or the iterations stop producing meaningful gains.

## 1. Capture Intent

Start with the conversation history if the workflow already emerged there. Otherwise ask for the missing pieces:

1. What should this skill enable the agent to do?
2. When should the skill trigger?
3. What output format or workflow shape matters?
4. Should the skill include test cases or only instruction drafting?

If the task is objective, default toward evaluation. If the task is subjective, default toward lighter review.

## 2. Draft the Skill

Skills use this structure:

```text
skill-name/
├── SKILL.md
├── scripts/
├── references/
└── assets/
```

Focus on:

- `name`: lowercase kebab-case, matching the directory name
- `description`: the main trigger signal; include what the skill does and when to use it
- a concise `SKILL.md` body with clear steps
- progressive disclosure through `references/` and `scripts/`

### Description guidance

Descriptions should be explicit enough to trigger when they should, but not so broad that they steal unrelated tasks. Favor user intent over implementation detail.

Good pattern:

```yaml
description: Use this skill when the user needs to build or debug browser-based tests for a local web app, capture screenshots, inspect rendered DOM state, or script a repeatable Playwright workflow.
```

### Writing guidance

- Prefer imperative instructions.
- Explain why a step matters when the reason is not obvious.
- Keep `SKILL.md` focused; if it grows too large, move detail into `references/`.
- Bundle scripts only when they remove repeated work or improve reliability.

## 3. Create Eval Prompts

After drafting the skill, create 2-3 realistic prompts that sound like something an actual user would say. Save them to `evals/evals.json`.

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 1,
      "prompt": "User task prompt",
      "expected_output": "What success looks like",
      "files": []
    }
  ]
}
```

See `references/schemas.md` for the full schema.

## 4. Run Test Cases

Put evaluation results in a sibling workspace directory:

```text
<skill-name>-workspace/
└── iteration-1/
    └── <eval-name>/
        ├── with_skill/
        │   └── outputs/
        └── without_skill/
            └── outputs/
```

### When the host supports isolated parallel runs

For each eval prompt, run:
- one execution with the skill enabled
- one baseline execution without the skill, or against the prior version if you are improving an existing skill

Launch the comparisons in the same round when possible so conditions stay comparable.

### When the host is single-session only

Run the prompts sequentially. If a true baseline is impractical, do a skill-only sanity pass and rely more on qualitative review.

### Eval metadata

Write an `eval_metadata.json` per eval directory:

```json
{
  "eval_id": 0,
  "eval_name": "descriptive-name-here",
  "prompt": "The user's task prompt",
  "assertions": []
}
```

While executions run, draft assertions if they are useful. Keep them objective and discriminating. Avoid assertions that would pass for obviously wrong outputs.

### Timing and telemetry

If the host exposes timing or token data, save it to `timing.json`. If it does not, capture only the wall-clock fields you can measure and leave the rest absent rather than inventing values.

## 5. Grade, Aggregate, and Review

Once runs finish:

1. Grade each run using `agents/grader.md` or an equivalent inline review.
2. Save grades to `grading.json`.
3. Aggregate quantitative results:

```bash
uv run python -m scripts.aggregate_benchmark <workspace>/iteration-N --skill-name <name>
```

4. Review the benchmark for patterns using `agents/analyzer.md`.
5. Launch the review UI with `eval-viewer/generate_review.py`.

If a browser is available, open the live review server. If not, use `--static <output_path>` and work from the exported HTML plus downloaded `feedback.json`.

Always use the bundled review generator instead of writing custom review pages.

## 6. Improve the Skill

Use all available evidence:

- the user's feedback
- the output files
- the execution transcripts
- the benchmark data

Improve the skill by generalizing from the failures, not by overfitting to one prompt.

Look for:

- vague instructions
- repeated work that should become a script
- unnecessary steps that burn time or tokens
- missing edge-case guidance
- assertions that are too weak to tell good output from bad output

Then rerun the same eval set into a new `iteration-N+1/` directory and compare again.

## 7. Optional Blind Comparison

For a stricter comparison between two versions:

- use `agents/comparator.md` for blind output judging
- use `agents/analyzer.md` to inspect why the winning version performed better

This is optional. Most workflows do well with the normal review loop.

## 8. Optional Description Optimization

After the skill works well, improve the frontmatter description so the skill triggers more reliably.

### Step 1: Create trigger eval queries

Build about 20 realistic queries:
- 8-10 should trigger
- 8-10 should not trigger

The negative cases should be near misses, not obviously unrelated prompts.

### Step 2: Review with the user

Use `assets/eval_review.html` to let the user edit the trigger-eval set and export it as JSON.

Write the filled template to a temporary HTML file in a cross-platform temp directory, then open it with whatever file-opening method your environment supports.

### Step 3: Choose an execution path

#### Manual path

If the host does not expose programmatic trigger checks, review the queries manually and revise the description by hand.

#### Automated path

Use `scripts/run_eval.py` with a small adapter command that knows how to test your current host. The adapter receives these environment variables:

- `QUERY`
- `SKILL_NAME`
- `SKILL_PATH`
- `SKILL_DESCRIPTION`
- `MODEL_HINT`

It must print either:

- JSON like `{"triggered": true}`
- or plain `TRIGGERED` / `NOT_TRIGGERED`

Then you can run:

```bash
uv run python -m scripts.run_eval \
  --eval-set <path-to-trigger-eval.json> \
  --skill-path <path-to-skill> \
  --executor-command "<your-adapter-command>" \
  --model <optional-model-hint> \
  --verbose
```

For iterative optimization, `scripts/run_loop.py` combines trigger evaluation and description improvement:

```bash
uv run python -m scripts.run_loop \
  --eval-set <path-to-trigger-eval.json> \
  --skill-path <path-to-skill> \
  --executor-command "<your-trigger-adapter>" \
  --improver-command "<optional-description-improver>" \
  --model <optional-model-hint> \
  --verbose
```

If you omit `--improver-command`, the loop falls back to the bundled heuristic improver.

### Step 4: Apply the result

Take the best-performing description, compare it to the current one, then update `SKILL.md`.

## Packaging

When the skill is ready, export it with:

```bash
uv run python -m scripts.package_skill <path/to/skill-folder>
```

This produces a `.zip` archive by default. Use `--format skill` only when you specifically need that compatibility suffix.

## Reference Files

- `agents/grader.md` - grade assertions against outputs
- `agents/comparator.md` - blind A/B comparison
- `agents/analyzer.md` - benchmark analysis and winner/loser diagnosis
- `references/schemas.md` - JSON schemas for eval artifacts

Keep the loop tight:

- understand the workflow
- draft or revise the skill
- run realistic prompts
- review outputs with the user
- improve the skill
- package the finished result
