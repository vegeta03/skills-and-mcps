# skills-and-mcps

A small, version-controlled collection of Agent Skills plus a reserved area for MCP server projects. The skills teach agents how to build MCP servers, author and benchmark skills, and run Playwright-based web app checks.

## What’s in this repository

| Path                 | Purpose                                                                                                    |
| -------------------- | ---------------------------------------------------------------------------------------------------------- |
| [`skills/`](skills/) | Installable skill packages (each folder is one skill with a root `SKILL.md`).                              |
| [`mcps/`](mcps/)     | Placeholder for future MCP server code or notes; currently only keeps the directory in git via `.gitkeep`. |

### Skills (current)

| Skill              | Folder                                           | Summary                                                                                                                                                                                                                                                                           |
| ------------------ | ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **mcp-builder**    | [`skills/mcp-builder`](skills/mcp-builder)       | End-to-end workflow for MCP servers: research, TypeScript/Python implementation (Zod/Pydantic, transports), testing with MCP Inspector, and XML-based evaluation suites. References live under `reference/`; helper scripts under `scripts/` (`connections.py`, `evaluation.py`). |
| **skill-creator**  | [`skills/skill-creator`](skills/skill-creator)   | Loop for drafting skills, writing evals, grading outputs, and packaging. Includes agent prompt templates (`agents/`), schemas (`references/schemas.md`), eval viewer (`eval-viewer/`), and Python tooling (`scripts/` e.g. `run_eval.py`, `run_loop.py`, `package_skill.py`).     |
| **webapp-testing** | [`skills/webapp-testing`](skills/webapp-testing) | Playwright-focused testing for local or static apps: `scripts/with_server.py` for process lifecycle, examples under `examples/`, and patterns for screenshots, DOM reconnaissance, and `artifacts/` output.                                                                       |

Each skill includes `LICENSE.txt` (Apache License 2.0). Third-party and upstream protocol details are pointed to from the skill bodies rather than vendored here.

## Using these skills

Each item under [`skills/`](skills/) is a self-contained skill: a directory whose name should match the `name` field in that folder’s `SKILL.md` frontmatter. How a host discovers and loads skills (paths, packaging, invocation) depends on the implementation; the portable format and conventions are defined by the [Agent Skills open standard](https://agentskills.io/).

To adopt a skill from this repo, copy or symlink the skill directory into the location your environment expects, or vendor the tree as a subtree—whichever matches your workflow and the standard’s layout rules.

## Prerequisites (when you run the bundled scripts)

- **Python:** Scripts are written for modern Python; use [**uv**](https://docs.astral.sh/uv/) to run them (`uv run python ...`), consistent with the **webapp-testing** skill.
- **mcp-builder (TypeScript path):** The skill recommends [**bun**](https://bun.sh/) for builds and `bunx @modelcontextprotocol/inspector` for inspection.
- **webapp-testing:** Install Playwright browsers for your environment when you run the examples (follow Playwright’s setup for Python).

The [`skills/mcp-builder/scripts/requirements.txt`](skills/mcp-builder/scripts/requirements.txt) documents that the bundled evaluation scorer has no extra third-party requirements.

## Repository hygiene

- **Do not commit** `__pycache__/`, virtual environments, `.env` files, or local **artifacts** from browser runs; they are listed in [`.gitignore`](.gitignore).
- If you add Node/Bun MCP projects under `mcps/`, `node_modules/` is already ignored.

## Analysis summary

This repo is intentionally **documentation- and workflow-centric**: it ships portable `SKILL.md` trees plus minimal Python helpers, not a single application entrypoint. The three skills complement each other (author MCP servers → author and evaluate skills → test web UIs). The `mcps/` directory is a structural hook for future server implementations without mixing them into the skill definitions.

## Learn more

- [Agent Skills open standard](https://agentskills.io/)
- [Model Context Protocol](https://modelcontextprotocol.io/)
