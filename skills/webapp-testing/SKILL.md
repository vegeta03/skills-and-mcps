---
name: webapp-testing
description: Use Playwright-based browser automation to test local or static web applications, especially when you need repeatable UI checks, screenshots, DOM inspection, or console-log capture. Prefer this skill when built-in browser tooling is unavailable, insufficient, or when you need a scriptable test artifact.
license: Complete terms in LICENSE.txt
---

# Web Application Testing

Use native Python Playwright scripts to inspect, test, and debug web apps. This skill is most useful when you need repeatable automation, saved artifacts, or CI-friendly browser checks.

## Helper Script

- `scripts/with_server.py` manages server lifecycle for one or more local services.

Run helper scripts with `--help` before reading or modifying them. Treat them as black-box utilities unless you genuinely need custom behavior.

## Choose an Approach

```text
User task -> Is it static HTML?
    |-- Yes -> Read the HTML directly, derive selectors, then script the interaction.
    |
    `-- No -> Is the app already running?
        |-- No -> Use `uv run python scripts/with_server.py --help`, then start the app and your Playwright script together.
        |
        `-- Yes -> Use reconnaissance first:
            1. Navigate and wait for `networkidle`
            2. Capture the rendered state
            3. Derive selectors from what actually rendered
            4. Execute actions and assertions
```

If your host already provides strong browser automation tools, use those when they are faster or better integrated. Prefer this skill when you need a reusable script, deterministic artifact output, or headless execution outside the current chat session.

## Example: `with_server.py`

Preferred pattern: keep each server command simple and supply directories separately with `--server-cwd`.

**Single server**

```bash
uv run python scripts/with_server.py \
  --server "bun run dev" \
  --port 5173 \
  -- uv run python your_automation.py
```

**Multiple servers**

```bash
uv run python scripts/with_server.py \
  --server "uv run python server.py" --server-cwd backend --port 3000 --health-url http://127.0.0.1:3000/health \
  --server "bun run dev" --server-cwd frontend --port 5173 \
  -- uv run python your_automation.py
```

Compatibility fallback: shell-style commands such as `cd backend && ...` still work, but prefer `--server-cwd` because it is clearer and more portable.

## Automation Script Pattern

Write automation files that contain only Playwright logic. Let `with_server.py` handle process lifecycle.

```python
from pathlib import Path
from playwright.sync_api import sync_playwright

artifacts_dir = Path("artifacts")
artifacts_dir.mkdir(exist_ok=True)

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("http://127.0.0.1:5173")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=str(artifacts_dir / "inspect.png"), full_page=True)
    browser.close()
```

## Reconnaissance Then Action

1. Capture the rendered state after `networkidle`:

   ```python
   from pathlib import Path

   artifacts_dir = Path("artifacts")
   artifacts_dir.mkdir(exist_ok=True)

   page.screenshot(path=str(artifacts_dir / "inspect.png"), full_page=True)
   content = page.content()
   buttons = page.locator("button").all()
   ```

2. Derive selectors from the rendered output, not from assumptions.
3. Execute actions using the selectors you verified.

## Common Pitfall

Do **not** inspect a dynamic app before waiting for `page.wait_for_load_state("networkidle")`. Many broken selectors come from inspecting the DOM too early.

## Best Practices

- Use `sync_playwright()` for focused scripts.
- Always close the browser.
- Prefer stable selectors: roles, labels, text, IDs, or explicit test attributes.
- Save outputs to a cross-platform location such as `artifacts/`.
- Use explicit waits like `page.wait_for_selector()` when a flow remains dynamic after initial load.

## Reference Files

- `examples/element_discovery.py` - discover buttons, links, and form fields
- `examples/static_html_automation.py` - automate local `file://` HTML
- `examples/console_logging.py` - capture console logs during automation