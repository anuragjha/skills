#!/usr/bin/env python3
"""spec-mindmap: an OpenAPI spec or an MCP tool list -> an interactive mind map.

Deterministic and dependency-free: the map is derived entirely from the spec,
so two runs on the same spec produce the same map, and a diff between two
runs is a diff of the API surface.

Input (auto-detected):
  - An OpenAPI 3.x document (has "openapi" + "paths")
  - An MCP tools/list result (has "tools": [{name, description, inputSchema}])

Output:
  - Markdown in markmap's dialect (default), or a self-contained HTML page
    with the interactive map (--html)

Usage:
  python3 spec_mindmap.py openapi.json > map.md
  python3 spec_mindmap.py openapi.json --html > map.html
  python3 spec_mindmap.py tools.json --html --title "My MCP server" > map.html

Reading the map: one branch per group/tag, one node per operation or tool,
then every parameter and body field, with enums spelled out, defaults and
bounds annotated, and required fields in bold. Every leaf is a value an
eval can exercise.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

MAX_DEPTH = 3  # nesting depth for body/argument properties


# ---------------------------------------------------------------- schema -> lines

def resolve(spec: dict, node: Any) -> Any:
    """Follow a $ref to its definition."""
    seen = 0
    while isinstance(node, dict) and "$ref" in node and seen < 10:
        target: Any = spec
        for part in node["$ref"].lstrip("#/").split("/"):
            if not isinstance(target, dict) or part not in target:
                return {}
            target = target[part]
        node = target
        seen += 1
    return node


def pick_non_null(spec: dict, schema: dict) -> dict:
    """The meaningful branch of an anyOf/oneOf that is just `X | null`."""
    for key in ("anyOf", "oneOf"):
        if key in schema:
            for sub in schema[key]:
                sub = resolve(spec, sub)
                if sub.get("type") != "null":
                    return sub
    return schema


def type_label(spec: dict, schema: dict) -> str:
    """A short human label for a schema: type, enum, format, bounds, default."""
    schema = resolve(spec, schema)
    for key in ("anyOf", "oneOf"):
        if key in schema:
            parts = [type_label(spec, s) for s in schema[key]]
            parts = [p for p in parts if p != "null"]
            return " | ".join(dict.fromkeys(parts)) or "null"
    t = schema.get("type", "object" if "properties" in schema else "any")
    if "enum" in schema:
        return "enum: " + " / ".join(str(v) for v in schema["enum"])
    if "const" in schema:
        return f"const {json.dumps(schema['const'])}"
    bits = [str(t)]
    if schema.get("format"):
        bits.append(str(schema["format"]))
    bounds = []
    for k, mark in (
        ("minimum", ">="), ("maximum", "<="),
        ("minLength", "len>="), ("maxLength", "len<="),
        ("minItems", "items>="), ("maxItems", "items<="),
    ):
        if k in schema:
            bounds.append(f"{mark}{schema[k]}")
    if bounds:
        bits.append(",".join(bounds))
    if "default" in schema:
        bits.append(f"default {json.dumps(schema['default'])}")
    return " ".join(bits)


def schema_lines(spec: dict, schema: dict, indent: int, depth: int = 0) -> list[str]:
    """Bullet lines for a schema's properties, flags and enums."""
    schema = pick_non_null(spec, resolve(spec, schema))
    lines: list[str] = []
    pad = "  " * indent
    if schema.get("type") == "array":
        item = pick_non_null(spec, resolve(spec, schema.get("items", {})))
        if item.get("properties") and depth < MAX_DEPTH:
            lines.append(f"{pad}- [] items")
            lines += schema_lines(spec, item, indent + 1, depth + 1)
        return lines
    required = set(schema.get("required", []))
    for name, prop in (schema.get("properties") or {}).items():
        label = type_label(spec, prop)
        star = "**" if name in required else ""
        lines.append(f"{pad}- {star}{name}{star} · {label}")
        inner = pick_non_null(spec, resolve(spec, prop))
        if inner.get("type") == "array":
            inner = pick_non_null(spec, resolve(spec, inner.get("items", {})))
        if inner.get("properties") and depth < MAX_DEPTH:
            lines += schema_lines(spec, inner, indent + 1, depth + 1)
    return lines


# ---------------------------------------------------------------- OpenAPI mode

def operation_lines(spec: dict, method: str, path: str, op: dict, indent: int) -> list[str]:
    pad = "  " * indent
    oid = op.get("operationId", f"{method} {path}")
    lines = [f"{pad}- **{oid}** `{method.upper()}`"]
    pad2 = "  " * (indent + 1)
    for p in op.get("parameters", []):
        p = resolve(spec, p)
        star = "**" if p.get("required") else ""
        label = type_label(spec, p.get("schema", {}))
        lines.append(f"{pad2}- {star}{p['name']}{star} ({p['in']}) · {label}")
    body = op.get("requestBody")
    if body:
        body = resolve(spec, body)
        for ctype, content in (body.get("content") or {}).items():
            if "json" in ctype and content.get("schema"):
                lines.append(f"{pad2}- body")
                lines += schema_lines(spec, content["schema"], indent + 2)
                break
    return lines


def openapi_map(spec: dict, title: str | None) -> str:
    """The whole API: tag -> operation -> inputs."""
    by_tag: dict[str, list[tuple[str, str, dict]]] = {}
    count = 0
    for path, methods in spec.get("paths", {}).items():
        for method, op in methods.items():
            if method not in ("get", "post", "put", "patch", "delete", "head", "options"):
                continue
            count += 1
            for tag in op.get("tags", ["untagged"]):
                by_tag.setdefault(tag, []).append((method, path, op))
    info = spec.get("info", {})
    name = title or f"{info.get('title', 'API')} {info.get('version', '')}".strip()
    out = [f"# {name} — {count} operations", ""]
    for tag in sorted(by_tag):
        ops = by_tag[tag]
        out.append(f"## {tag} ({len(ops)})")
        for method, path, op in ops:
            out += operation_lines(spec, method, path, op, 0)
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- MCP mode

def mcp_map(doc: dict, title: str | None) -> str:
    """An MCP tools/list result: tool -> arguments -> enums and flags."""
    tools = doc.get("tools") or doc.get("result", {}).get("tools") or []
    name = title or "MCP tool surface"
    out = [f"# {name} — {len(tools)} tools", ""]
    for tool in tools:
        hints = tool.get("annotations") or {}
        marks = []
        if hints.get("readOnlyHint"):
            marks.append("read-only")
        if hints.get("destructiveHint") is False:
            marks.append("additive")
        suffix = f" `{', '.join(marks)}`" if marks else ""
        out.append(f"## {tool['name']}{suffix}")
        schema = tool.get("inputSchema") or {}
        lines = schema_lines(schema, schema, 0)
        out += lines or ["- (no arguments)"]
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- HTML wrapper

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root { --bg: #fafaf8; --fg: #1b1f23; --muted: #6a7178; --line: #e3e4e0; }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #14171a; --fg: #e8eaec; --muted: #9aa2aa; --line: #2a2f34; color-scheme: dark; }
  }
  html, body { height: 100%; margin: 0; }
  body { background: var(--bg); color: var(--fg); font-family: system-ui, sans-serif;
         display: flex; flex-direction: column; padding: 0 16px; }
  header { padding: 14px 0 10px; border-bottom: 1px solid var(--line); }
  h1 { font-size: 17px; margin: 0; }
  .hint { color: var(--muted); font-size: 12px; padding: 6px 0 10px; }
  main { flex: 1; min-height: 0; }
  svg.mindmap { width: 100%; height: 100%; color: var(--fg); }
</style>
</head>
<body>
<header><h1>__TITLE__</h1></header>
<main><svg class="mindmap"></svg></main>
<div class="hint">Click a node to fold or unfold it · scroll to zoom · drag to pan ·
<a href="#" id="refit">re-center</a>. Bold = required.</div>
<script type="text/template" id="map-source">__MARKDOWN__</script>
__SCRIPTS__
<script>
  const { Transformer, Markmap, deriveOptions } = window.markmap;
  const md = document.getElementById("map-source").textContent;
  const { root } = new Transformer().transform(md);
  // Wrap node text to the screen, so narrow viewports read in full.
  const maxWidth = Math.min(420, Math.max(220, window.innerWidth - 72));
  const options = deriveOptions({ initialExpandLevel: 2, maxWidth, colorFreezeLevel: 2 });
  const mm = Markmap.create(document.querySelector("svg.mindmap"), options, root);
  document.getElementById("refit").addEventListener("click", (e) => {
    e.preventDefault();
    mm.fit();
  });
  let refitTimer;
  addEventListener("resize", () => {
    clearTimeout(refitTimer);
    refitTimer = setTimeout(() => mm.fit(), 200);
  });
</script>
</body>
</html>
"""


CDN_SCRIPTS = [
    "https://cdn.jsdelivr.net/npm/d3@7.8.5/dist/d3.min.js",
    "https://cdn.jsdelivr.net/npm/markmap-lib@0.18.12/dist/browser/index.iife.js",
    "https://cdn.jsdelivr.net/npm/markmap-view@0.18.12/dist/browser/index.js",
]


def script_tags(offline: bool) -> str:
    """CDN script tags, or (--offline) the same pinned scripts inlined so the
    page renders with no network at all. Offline needs network once, at
    generation time, to fetch the pinned versions."""
    if not offline:
        return "\n".join(f'<script src="{url}"></script>' for url in CDN_SCRIPTS)
    import urllib.request
    parts = []
    for url in CDN_SCRIPTS:
        with urllib.request.urlopen(url) as resp:  # noqa: S310 — pinned https URLs above
            js = resp.read().decode("utf-8")
        if "</script" in js:
            raise SystemExit(f"{url} contains '</script', cannot be inlined safely")
        parts.append(f"<script>\n{js}\n</script>")
    return "\n".join(parts)


def to_html(markdown: str, title: str, offline: bool = False) -> str:
    if "</script" in markdown:
        raise SystemExit("spec contains '</script', which cannot be embedded safely")
    return (
        HTML_TEMPLATE
        .replace("__TITLE__", title)
        .replace("__SCRIPTS__", script_tags(offline))
        .replace("__MARKDOWN__", markdown)
    )


# ---------------------------------------------------------------- entry point

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", help="openapi.json, or an MCP tools/list result as JSON")
    ap.add_argument("--html", action="store_true", help="emit a self-contained HTML page instead of Markdown")
    ap.add_argument("--offline", action="store_true", help="with --html: inline the markmap scripts so the page needs no network to render")
    ap.add_argument("--title", help="map title (defaults to the spec's own title)")
    args = ap.parse_args()

    with open(args.spec, encoding="utf-8") as f:
        doc = json.load(f)

    if "paths" in doc:
        markdown = openapi_map(doc, args.title)
    elif "tools" in doc or "tools" in doc.get("result", {}):
        markdown = mcp_map(doc, args.title)
    else:
        raise SystemExit("unrecognized input: expected an OpenAPI document (paths) or an MCP tools/list result (tools)")

    if args.html:
        title = markdown.splitlines()[0].lstrip("# ").split(" — ")[0]
        sys.stdout.write(to_html(markdown, args.title or title, offline=args.offline))
    else:
        sys.stdout.write(markdown)


if __name__ == "__main__":
    main()
