---
name: mcp-builder
description: Guide for building high-quality MCP (Model Context Protocol) servers with clear tools, strong schemas, and realistic evaluation workflows. Use when creating or improving MCP servers for external APIs or services in TypeScript or Python.
license: Complete terms in LICENSE.txt
---

# MCP Server Development Guide

Create MCP servers that help agents complete real work through well-designed tools. Favor broad, composable API coverage first, then add higher-level workflow helpers only where they clearly reduce friction.

## Workflow

Build an MCP server in four phases:

### Phase 1: Research and Planning

#### 1. Understand modern MCP design

- Balance comprehensive endpoint coverage with carefully chosen workflow tools.
- Use descriptive, action-oriented tool names so agents can discover them quickly.
- Keep tool descriptions concise and filterable to reduce context overhead.
- Return actionable error messages with specific next steps.

#### 2. Study the MCP protocol

Start with the sitemap: `https://modelcontextprotocol.io/sitemap.xml`

Then retrieve the specific markdown pages you need, such as:
- `https://modelcontextprotocol.io/specification/draft.md`
- transport documentation for `streamable HTTP` and `stdio`
- tool, resource, and prompt definitions

Use whatever web or documentation retrieval capability your current host provides.

#### 3. Load framework documentation

Recommended defaults:
- **Language**: TypeScript when you need the broadest SDK and deployment compatibility
- **Transport**: `streamable HTTP` for remote servers, `stdio` for local tools

Read these resources:
- [📋 MCP Best Practices](./reference/mcp_best_practices.md)
- [⚡ TypeScript Guide](./reference/node_mcp_server.md)
- [🐍 Python Guide](./reference/python_mcp_server.md)
- TypeScript SDK README: `https://raw.githubusercontent.com/modelcontextprotocol/typescript-sdk/main/README.md`
- Python SDK README: `https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/README.md`

#### 4. Plan the server surface

- Review the target API's auth model, rate limits, data shapes, and pagination behavior.
- List the endpoints you need, starting with the most common read and write flows.
- Identify shared concerns early: auth client, retries, formatting helpers, pagination, and error handling.

### Phase 2: Implementation

#### 1. Set up project structure

Use the language-specific references for project layout and dependency choices:
- [⚡ TypeScript Guide](./reference/node_mcp_server.md)
- [🐍 Python Guide](./reference/python_mcp_server.md)

#### 2. Build shared infrastructure

Create focused utilities for:
- authenticated API access
- response normalization
- pagination helpers
- reusable error mapping

#### 3. Implement tools carefully

For each tool:

- Define strict input validation with Zod or Pydantic.
- Use clear parameter descriptions with examples where helpful.
- Prefer structured output schemas when the SDK supports them.
- Return both readable text and structured data when it improves downstream use.
- Set annotations accurately:
  - `readOnlyHint`
  - `destructiveHint`
  - `idempotentHint`
  - `openWorldHint`

### Phase 3: Review and Test

#### 1. Review the implementation

Check for:
- duplicated logic
- consistent error handling
- full typing coverage
- concise, descriptive tool metadata

#### 2. Build and test

**TypeScript**
- Run your package manager's build command. In this repo, prefer `bun run build`.
- Test with MCP Inspector. In this repo, prefer `bunx @modelcontextprotocol/inspector`.

**Python**
- Verify syntax with `uv run python -m py_compile your_server.py`
- Test with MCP Inspector

See the language guides for deeper checklists.

### Phase 4: Create Evaluations

After implementation, create evaluations that test whether an agent can use your MCP server to answer realistic, difficult questions.

Load [✅ Evaluation Guide](./reference/evaluation.md) for the complete workflow.

Use this process:
1. Inspect the available tools and understand their capabilities.
2. Explore the underlying content using read-only operations only.
3. Create 10 realistic, multi-step questions.
4. Verify every answer yourself before finalizing the file.

Each question should be:
- independent
- read-only
- realistic
- stable over time
- difficult enough to require multiple tool calls
- verifiable with a single string-comparable answer

Evaluation files use this XML shape:

```xml
<evaluation>
  <qa_pair>
    <question>Find the repository archived in Q3 2023 that previously had the most forks in the organization. What was its primary language?</question>
    <answer>Python</answer>
  </qa_pair>
</evaluation>
```

## Reference Files

Load these files progressively as needed:

- [📋 MCP Best Practices](./reference/mcp_best_practices.md)
- [⚡ TypeScript Guide](./reference/node_mcp_server.md)
- [🐍 Python Guide](./reference/python_mcp_server.md)
- [✅ Evaluation Guide](./reference/evaluation.md)

Use the upstream MCP docs and SDK READMEs for current protocol and library details. Keep this file focused on workflow, not on copying large external references into context.
