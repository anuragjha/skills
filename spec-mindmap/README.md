# spec-mindmap

Turn an **OpenAPI spec** or an **MCP server's tool list** into an
interactive mind map — every operation, parameter, flag and enum as a
foldable tree, rendered with [markmap](https://github.com/markmap/markmap).

Built for agent evals: when an agent is told to "touch everything" on an
API, the first question is what *everything* is. A reference page answers
it linearly; a mind map answers it as a territory. **Bold** nodes are
required, enums are spelled out in full, defaults and bounds sit on the
node — every leaf is a value an eval can exercise.

The converter is deterministic and dependency-free: the map is derived
entirely from the spec, so two runs on the same spec are identical, and a
diff between two maps is a diff of the API surface.

## Use

```sh
# OpenAPI document -> self-contained interactive HTML
python3 scripts/spec_mindmap.py openapi.json --html > map.html

# MCP tools/list result -> same
python3 scripts/spec_mindmap.py tools.json --html --title "My MCP server" > map.html

# Fully self-contained: inline the renderer so the page needs no network
python3 scripts/spec_mindmap.py tools.json --html --offline > map.html

# Raw markmap Markdown (for embedding, or for diffing two spec versions)
python3 scripts/spec_mindmap.py openapi.json > map.md
```

Input is auto-detected: a document with `paths` is treated as OpenAPI 3.x;
one with `tools` (bare or inside a JSON-RPC `result`) as an MCP
`tools/list` response. Python 3.10+, no packages to install.

## Use as an agent skill

This folder is an [agent skill](https://agentskills.io) — the same
`SKILL.md` format works in Claude Code and OpenAI Codex:

```sh
git clone https://github.com/anuragjha/skills
cp -r skills/spec-mindmap ~/.claude/skills/      # Claude Code
cp -r skills/spec-mindmap .agents/skills/        # Codex (repo-scoped)
```

Then ask the agent to "mind map this API" or "map this MCP server's tool
surface" and point it at the spec.

## Why this exists

While running a full live eval of an MCP server (28 tools over a
150+-operation API), the question "did we touch every combination" kept
coming back as a judgment call. The spec already knows the answer — it
just needed to be drawn. Existing tooling renders specs as reference
pages, which suit a human reading three endpoints; an eval needs the
whole territory at once.

## License

MIT
