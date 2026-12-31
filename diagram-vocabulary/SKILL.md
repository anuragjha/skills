---
name: diagram-vocabulary
description: The names of diagrams, charts and other visuals, and the phrases that get them out of an AI agent. Use when someone asks for a diagram, chart, visual or picture of something without naming the type, asks which diagram fits, wants a prompt for a visual, or asks what kinds of diagrams exist. Picks the type from the question being answered, then covers format, readability and checking the drawing against its source.
---

# Diagram vocabulary

Each section opens with a diagram. The text under it describes the diagram.

Naming the right diagram is most of the work: "sequence diagram" gets a better picture than
"show me how it works". Use this skill to pick a type and draw it, or to hand someone the words
to ask for it. The full list of names is in [references/catalog.md](references/catalog.md); read
it when the table below has no fit, or when someone asks what exists.

## 1. Pick the type from the question

```mermaid
flowchart TD
    Q["What is being asked?"] -->|"what are the parts"| A["C4 container"]
    Q -->|"who calls whom, in what order"| B["Sequence"]
    Q -->|"what is stored"| C["ER"]
    Q -->|"what states can it be in"| D["State machine"]
    Q -->|"what are the steps and choices"| E["Flowchart"]
    Q -->|"where does the data go"| F["Data flow"]
    Q -->|"what do the numbers say"| G["Chart"]
```

The first six diagrams above cover most software work. For the rest:

| The question | The diagram |
| --- | --- |
| Which team does each step? | Swimlane, BPMN |
| What depends on what? | Dependency graph |
| What runs where? | Deployment, network topology |
| What can an attacker reach? | Threat model with trust boundaries |
| Where does the time go? | Flame graph, trace waterfall |
| Why did it happen? | Fishbone, fault tree |
| When does each piece land? | Gantt, timeline |
| How do these ideas relate? | Mind map, concept map |
| How do the options compare? | Comparison matrix, 2×2 |
| How do values compare, change or spread? | Bar, line, histogram |
| How does a total split and flow? | Sankey, treemap, waterfall |

When two types fit, choose the one that answers the question with fewer boxes, and say why in
one line. Draw several types only when asked to compare them.

**Check:** state the question the picture answers in one sentence. If you cannot, ask for it.

## 2. Say it in one line

```mermaid
flowchart LR
    T["Type"] --> S["Subject"] --> F["Format"] --> H["What to show"] --> L["Level of detail"]
```

> Draw a **[type]** of **[subject]** in **[format]**, showing **[what matters]**, at
> **[level of detail]**.

For example: "Draw a sequence diagram of the login flow in Mermaid, showing failures and
retries, at service level."

Phrases to add to it, or to hand to someone:

| Phrase | What it gets |
| --- | --- |
| "Pick the best diagram type for this and say why" | The choice made for you |
| "Visualize this as 5 different diagram types" | Views to compare |
| "Give me the C4 model, levels 1 to 3" | A system from zoomed out to zoomed in |
| "Diagram the happy path, then the failure paths" | The cases that get missed |
| "Trace one request end to end as a sequence diagram" | How the code really runs |
| "Reverse-engineer an ER diagram from the code" | The real data model |
| "Before/after architecture diagram" | What a change does |
| "Max 12 nodes, label every arrow, group by layer, add a legend" | A readable picture |
| "Only draw what you verified in the code, and cite files" | Fewer invented boxes |
| "Make it an interactive HTML page" | Something to click and zoom |

**Check:** a request you hand over has all five parts filled in, with no brackets left.

## 3. Pick the format from where it will live

```mermaid
flowchart TD
    W["Where will it live?"] -->|"GitHub, docs, chat"| M["Mermaid"]
    W -->|"full UML"| P["PlantUML"]
    W -->|"large dependency graph"| G["Graphviz DOT"]
    W -->|"architecture as code"| D["D2 or Structurizr"]
    W -->|"edited by hand later"| X["Excalidraw or draw.io"]
    W -->|"presented or explored"| H["SVG or HTML"]
    W -->|"data chart"| V["Vega-Lite, Plotly or D3"]
    W -->|"terminal, code comment"| A["ASCII"]
```

Use Mermaid when nothing else is said: it is text, it diffs, and GitHub renders it. It has no
native form for many types in the catalog (a flame graph or a box plot, say), and newer types may
not render where an older Mermaid is installed. Then draw the type as SVG or HTML instead of
forcing it into a flowchart, or say what was used in its place.

**Check:** the format renders in the place the reader will open it.

## 4. Keep it readable and true

```mermaid
flowchart LR
    R["Read the source"] --> D["Draw"] --> V["Render"] --> C{"Every box and arrow has a source?"}
    C -->|no| R
    C -->|yes| S["Ship"]
```

- One question per diagram. Over about 12 nodes, split it: an overview, then one per part.
- Label every arrow with what passes along it. An unlabeled arrow only says "related".
- Keep one level of detail. A function beside a whole service misleads.
- Use the names the code uses, so a reader can search for them.
- Add a legend when color or line style means something, and never rely on color alone.
- Draw what the source shows. Mark a guess as a guess, with a dashed line or a note.

**Check:**

1. The diagram was rendered, not only written; a syntax error shows as nothing at all.
2. Each box and arrow traces to a file, a document or something the user said.
3. Failure paths are drawn, or the text says they were left out.
