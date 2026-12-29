---
name: spec-mindmap
description: Turn an OpenAPI spec or an MCP server's tool list into an interactive mind map — every operation, parameter, flag and enum as a foldable tree. Use when asked to visualize, map, or audit an API surface or MCP tool surface, to compare two versions of one, or to plan eval coverage ("did we touch everything").
---

# spec-mindmap

Each section opens with a diagram, and the text under it describes the diagram.

```mermaid
flowchart LR
    S["Spec, JSON"] -->|"same spec, same map"| C["spec_mindmap.py"]
    C --> T["Tree: tool, parameter, enum value"]
    T --> A["Audit the surface"]
    T --> E["Plan eval coverage"]
    T --> D["Diff two versions"]
```

Build a mind map of an API or MCP tool surface from its machine-readable
description. The map is deterministic — derived entirely from the spec — so
two runs on the same spec are identical, and a diff of two maps is a diff of
the surface.

## Steps

```mermaid
flowchart LR
    O["OpenAPI: openapi.json"] --> F["1 Local JSON file"]
    M["MCP: tools/list result"] --> F
    F --> R["2 spec_mindmap.py"]
    R -->|"--html"| H["map.html, renderer from a CDN"]
    R -->|"--html --offline"| I["map.html, renderer inlined"]
    R -->|"no flag"| K["Markdown, to embed or diff"]
    H --> D["3 Open or publish"]
    I --> D
```

1. **Get the spec as a local JSON file.**
   - OpenAPI: fetch the service's `openapi.json` (FastAPI serves it at
     `/openapi.json`; many services link it from their docs page).
   - MCP: capture a `tools/list` result as JSON — either from the harness's
     own tool listing, or by calling the server once and saving the response.
     A file shaped `{"tools": [...]}` or a full JSON-RPC result both work.

2. **Run the converter** (dependency-free, Python 3.10+):

   ```sh
   python3 scripts/spec_mindmap.py spec.json --html > map.html
   # add --offline to inline the renderer: the page then opens with no network
   # (for embedding in a blog post, docs site, or an email attachment)
   ```

   Omit `--html` for raw markmap Markdown (useful for embedding, or for
   diffing two versions of the surface). `--title "Name"` overrides the
   map's title.

3. **Deliver the map.** `map.html` is self-contained (markmap and d3 load
   from cdn.jsdelivr.net, pinned). Open it in a browser, or publish it
   wherever the harness publishes pages.

## Reading the map

```mermaid
flowchart LR
    R["API"] --> T["Tag or tool"]
    T --> P1["<b>status</b>: bold, so required"]
    T --> P2["limit: default 20, max 100"]
    P1 --> E1["open"]
    P1 --> E2["closed"]
    E1 & E2 & P2 -.->|"each leaf"| C["A value an eval can exercise"]
```

- One branch per tag (OpenAPI) or tool (MCP); leaves are parameters and
  body fields.
- **Bold** = required. Enums are spelled out in full; defaults and bounds
  are annotated on the node.
- Every leaf is a value an eval can exercise — the map is a coverage
  checklist drawn as a tree.

## Comparing versions

```mermaid
flowchart LR
    A["Old spec"] -->|"no --html"| M1["old.md"]
    B["New spec"] -->|"no --html"| M2["new.md"]
    M1 --> D["diff"]
    M2 --> D
    D --> L["Added tools, renamed parameters, changed enums"]
```

Generate Markdown (no `--html`) from two versions of the spec and diff the
two files: added tools, renamed parameters, and changed enums appear as
ordinary diff lines.
