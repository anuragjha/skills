# skills

Agent skills I build for my own work, published for anyone to use. Each
folder is a self-contained skill in the open
[agent skills](https://agentskills.io) format — the same `SKILL.md` works
in Claude Code and OpenAI Codex.

## Install

```sh
git clone https://github.com/anuragjha/skills
cp -r skills/<skill-name> ~/.claude/skills/      # Claude Code
cp -r skills/<skill-name> .agents/skills/        # Codex (repo-scoped)
```

## The skills

| Skill | What it does |
| --- | --- |
| [spec-mindmap](spec-mindmap/) | Turns an OpenAPI spec or an MCP server's tool list into an interactive mind map — every operation, parameter, flag and enum as a foldable tree. Built for eval coverage: bold = required, enums spelled out, and a diff of two maps is a diff of the API surface. |

## License

MIT
