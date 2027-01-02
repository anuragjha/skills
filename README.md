# skills

[![skills.sh](https://skills.sh/b/anuragjha/skills)](https://skills.sh/anuragjha/skills)

Agent skills I build for my own work, published for anyone to use. Each
folder is a self-contained skill in the open
[agent skills](https://agentskills.io) format — the same `SKILL.md` works
in Claude Code and OpenAI Codex.

## Install

Any agent, through the [skills.sh](https://skills.sh) directory:

```sh
npx skills add anuragjha/skills
```

Claude Code, as a plugin marketplace:

```
/plugin marketplace add anuragjha/skills
/plugin install spec-mindmap@anuragjha-skills
```

Or plainly, by copying a folder:

```sh
git clone https://github.com/anuragjha/skills
cp -r skills/<skill-name> ~/.claude/skills/      # Claude Code
cp -r skills/<skill-name> .agents/skills/        # Codex (repo-scoped)
```

## The skills

| Skill | What it does |
| --- | --- |
| [spec-mindmap](spec-mindmap/) | Turns an OpenAPI spec or an MCP server's tool list into an interactive mind map — every operation, parameter, flag and enum as a foldable tree. Built for eval coverage: bold = required, enums spelled out, and a diff of two maps is a diff of the API surface. |
| [eval-loop](eval-loop/) | A field guide for building an eval loop for an LLM system or MCP server: coverage denominators, agent-run evals, judge panels and their bias rules, review rounds — every rule traced to a primary source. |
| [python-software-engineering](python-software-engineering/) | Principles for writing and reviewing Python as a typed language, like strict TypeScript: decide from the data you hold, one truth per fact, safe by construction, Pydantic at every boundary, unions narrowed, no `Any`, keyword-only arguments, one writer per record, reuse of the mechanisms already in the code. Every step ends with a type check, and the checker runs in strict mode. |
| [distributed-systems-engineering](distributed-systems-engineering/) | Principles for code that runs as many processes, workers or threads against shared sources of truth. Starts with the timed local cache: keep a value in the runtime's own memory for a fixed window so reads stop costing a network call each, with tested asyncio and thread versions. |
| [diagram-vocabulary](diagram-vocabulary/) | The names of diagrams, charts and other visuals, and the phrases that get them out of an AI agent. Picks the type from the question being asked and the format from where it will live, with a catalog of names grouped by purpose. |
| [council-review](council-review/) | Reviews a pull request with a council: judges review alone through one lens each, a debate tries to refute every finding, and each survivor is proven by running its code path (a failing test, a browser run, a replay, a mutation). One review, verdict first, every finding as the user's understanding against the actual result. |

## License

MIT
