---
name: spec-mindmap
description: Turn an OpenAPI spec or an MCP server's tool list into an interactive mind map — every operation, parameter, flag and enum as a foldable tree. Use when asked to visualize, map, or audit an API surface or MCP tool surface, to compare two versions of one, or to plan eval coverage ("did we touch everything").
---

# spec-mindmap

Build a mind map of an API or MCP tool surface from its machine-readable
description. The map is deterministic — derived entirely from the spec — so
two runs on the same spec are identical, and a diff of two maps is a diff of
the surface.

## Steps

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

- One branch per tag (OpenAPI) or tool (MCP); leaves are parameters and
  body fields.
- **Bold** = required. Enums are spelled out in full; defaults and bounds
  are annotated on the node.
- Every leaf is a value an eval can exercise — the map is a coverage
  checklist drawn as a tree.

## Comparing versions

Generate Markdown (no `--html`) from two versions of the spec and diff the
two files: added tools, renamed parameters, and changed enums appear as
ordinary diff lines.
