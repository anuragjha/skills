---
name: eval-loop
description: Research-backed pointers for building an eval loop for an LLM system, agent, or MCP server. Use when designing or running an eval — planning coverage, choosing judges, grading with LLM-as-judge, structuring review rounds — or when asked how to evaluate a tool surface end to end.
---

# eval-loop

Each section opens with a diagram. The text under it describes the diagram: the rules, and the
evidence behind them.

A field guide for building an eval loop: how to know what to cover, how to
run the eval, how to judge the results without fooling yourself, and how to
keep the loop improving. Every rule traces to a primary source (listed at
the end) or to an end-to-end eval of a production MCP server.

## The shape of the loop

```mermaid
flowchart TD
    M["1 Map"] -->|"full surface"| R["2 Run"]
    R -->|"graded evidence"| J["3 Judge"]
    J -->|findings| F["4 Fix"]
    F -->|"new version"| D["5 Diff"]
    D -->|"what moved is the next scope"| M
```

Five stages; the output of the last feeds the first.

1. **Map** — enumerate the full surface from the spec.
2. **Run** — an agent executes everything on the map.
3. **Judge** — a diverse panel grades against explicit metrics.
4. **Fix** — an implementer outside the panel applies changes.
5. **Diff** — what moved since last time is the next run's to-do list.

Each stage has its own failure mode: a run without a map has no
denominator, a judge without metrics grades on vibes, a panel that edits
its own fixes drifts, and a loop that never diffs re-tests what already
passed.

## Coverage: draw the denominator first

```mermaid
flowchart TD
    S["Spec: OpenAPI or tools/list"] -->|"deterministic script"| I["Inventory: every tool, parameter, enum, bound"]
    I --> L["Every leaf is a test value"]
    L --> O["Surface minus exercised = coverage owed"]
    I -->|"gateway tool, open object"| H["Hidden surface"] -->|"second map from the layer below"| I
    P["Inventory before the deploy"] --> D["Diff"]
    I --> D
    D --> N["Scope of the next eval"]
```

"We tested it" is not a number until you know what *everything* is. The
spec already knows; derive coverage from it, mechanically.

- **Enumerate the surface deterministically.** Turn the OpenAPI document or
  the MCP `tools/list` result into a complete, reproducible inventory:
  every tool or operation, every parameter, every enum value, every default
  and bound, required fields marked. Two runs on the same spec must produce
  the same inventory — determinism is what makes it a measuring instrument.
  The [spec-mindmap](../spec-mindmap/) skill in this repo does exactly
  this; any script with the same property works.
- **Every leaf is a test value.** An enum with seven values is seven cases;
  a max length is a boundary probe; a default is a check that omitting the
  field really produces it. Surface minus exercised equals coverage owed.
- **Diff two inventories to get the next eval's scope.** After a deploy,
  the diff is exactly what changed and exactly what the next run must
  cover; unchanged branches that passed before can be sampled.
- **Count what the surface hides.** A gateway tool appears as one leaf
  while many operations live behind it; an open `object` parameter hides
  per-action shapes. Name these in the inventory — they need a second map
  from the layer below, or they silently escape coverage.

## Running: an agent is the evaluator

```mermaid
flowchart TD
    M["Inventory"] --> A["Evaluating agent, dedicated account"]
    A -->|"every tool, transition and refusal"| S["MCP server"]
    S -->|"response, a claim"| A
    A -->|"recompute, read back, plain HTTP client"| V["Independent check"]
    V -->|evidence| G["Grade"]
    G --> W["Write-up"]
    A -->|"EVAL- prefix"| C["Clean up, then sweep in a fresh session"]
```

The users of an MCP server are agents, so the most faithful evaluation is
an agent using it — not a human clicking through, and not a test suite that
shares assumptions with the code it tests. Hand the agent the inventory and
the connection, then one instruction in roughly these words:

> Here is the map of the tool surface. Execute every tool on it. Drive
> every state transition. Probe the refusals on purpose — call things in
> the wrong order, reuse what must be unique, forge what must be signed.
> Verify results independently rather than trusting the response. Grade
> every answer, clean up what you created, and write up what you find.

The clause that earns its place is **verify independently**: an agent that
only reads responses grades the server by its own claims; one told to
verify recomputes the math, reads back what it just wrote, and steps
outside the API with a plain HTTP client.

Probe beyond the happy path:

- Every tool once, including the quiet ones.
- Every state transition, including undo and restore.
- Refusal quality, graded by one standard: can the next call be parsed out
  of the error? An error an agent can act on is part of the API.
- Numbers through every path that computes them.
- Outside the API: fetch signed URLs with a bare client, forge the token
  they check, confirm a URL honors only the method it was issued for.
- Idempotency first: same key + same body replays the first answer; same
  key + changed body is refused.
- A stale tool list: keep a session alive across a deploy and see what the
  server says to names it used to have.

Safety, set before the run: a dedicated eval account (some writes spend
what no cleanup returns); every record prefixed (`EVAL-`) so cleanup is a
filter; anything scheduled dated months out then cancelled; irreversible
classes (send, refund, anything that leaves the account) named outright and
allowed only to their refusal paths; every recipient on a domain you
control; and a sweep afterward in a fresh session, since the cleanup plan
inside the instruction runs only if the session finishes.

## Judging: panels, metrics, bias

```mermaid
flowchart LR
    W["Work, author hidden"] --> J1["Judge A"]
    W --> J2["Judge B"]
    W --> J3["Judge C"]
    J1 & J2 & J3 -->|"criteria, then grades with evidence"| C["Synthesis"]
    C -->|agree| S["Score that follows from the criteria"]
    C -->|split| X["Surface the split, never average it"]
```

One strong judge is the obvious design and the literature says it is the
wrong one.

```mermaid
flowchart TD
    P{"Three providers reachable?"} -->|yes| R1["Rung 1: one strong model from each"]
    P -->|no| M{"Three models from one provider?"}
    M -->|yes| R2["Rung 2: three different models"]
    M -->|no| R3["Rung 3: one model, three varied prompts"]
    R1 & R2 & R3 --> T["Report which rung was used"]
```

**The diversity ladder.** A panel of diverse judges correlates better with
human judgment than a single frontier judge, at a fraction of the cost —
and judges favor output from their own model family, which a cross-family
panel cancels. Convene the highest rung reachable, and report which:

1. **Providers** — one strong model from each of three providers
   (independent answers, anonymized peer review, a chairman synthesizes).
2. **Models** — three different models from one provider; never three
   copies of one model when siblings exist, since gains attributed to
   debate largely come from heterogeneity.
3. **Prompts** — one model, three deliberately varied prompts: different
   ordering of material, framing of the task, working persona. Varied
   prompts beat repeated sampling; on one model they are the only
   diversity there is.

Never present a lower rung as a higher one. Three same-model delegates
agreeing is weaker evidence than three providers agreeing, and their shared
silence weaker still.

```mermaid
flowchart TD
    T["Task"] --> C["3 to 6 criteria: what a 10 and a 5 look like"]
    C --> G["Grade each, with evidence"]
    G --> O["Overall score"]
    G -->|"after round 1"| U["Merge all judges' criteria"]
    U -->|"shared rubric"| N["Later rounds, comparable"]
```

**Metrics before grades.** Before reviewing, each judge derives 3–6
criteria specific to the task, stating for each what a 10 and a 5 look
like; then grades every criterion with evidence from the work, and the
overall score must follow from the criterion grades. After round 1, merge
the union of criteria into one shared rubric so later rounds are
comparable; a criterion only one judge found is a finding in itself.

```mermaid
flowchart LR
    B1["Favors its own family"] -->|"blind the authorship"| F["Fairer grade"]
    B2["Favors fluent style"] -->|"grade substance"| F
    B3["Favors a position"] -->|"both orders"| F
    B4["Follows other judges"] -->|"no cross-talk"| F
```

**Bias rules, at every rung:**

- Blind the authorship — never tell a judge who or what produced the work.
- Substance over style — stylistic fluency is the dominant judge bias on
  current models, ahead of position.
- Both orders for any pairwise comparison, or score independently.
- No cross-talk within a round.
- No invented scores: a judge that gives none is recorded as `no score`.
- A split vote is signal — surface it, never average it away.

## Rounds: where improvement comes from

```mermaid
flowchart TD
    J["Judges review, never edit"] -->|findings| I["Implementer fixes"]
    I -->|"re-run the probes that caught them"| V{"Plateau or growth warning?"}
    V -->|"no, new round on the merged rubric"| J
    V -->|yes| S["Stop"]
    X["A model reviews itself, no new input"] -.-> Z["Drift, not improvement"]
```

Models reviewing their own output without new input drift rather than
improve; multi-round gains come from external feedback entering the loop.

- The implementer applies fixes between rounds; judges never edit.
- One full review pass is one round; a fresh review after fixes starts a
  new round, graded against the merged rubric.
- Stop on plateau or on a growth warning — more rounds past that point
  produce churn.
- Fight scope creep; keeping scope limited is the loop operator's job.
- Findings double as regression tests: the probes that caught a finding,
  re-run as written, verify its fix.

## The meta-loop: evolving the eval itself

```mermaid
flowchart TD
    R["1 Declare the rubric"] --> P["2 Run a pass, grade the gap"]
    P --> Q{"Anything new?"}
    Q -->|yes| G["3 Aim the next pass at the gap"] --> P
    Q -->|"only rehashes"| S["4 Stop"]
    P -->|"technique adopted"| C["5 Hunt its counterpoint"] --> P
```

The same loop, one level up, improves the eval suite — a research loop
with no model training:

1. Declare the rubric before searching or building: the dimensions the
   finished eval must cover, and what counts as a passing probe or a
   primary source.
2. Run a pass, then grade the gap against the rubric.
3. Refine the next pass toward the gap, rather than repeating the first
   pass harder.
4. Stop at convergence: when a pass returns only rehashes.
5. For every adopted technique, run one pass hunting its counterpoint.
   (That pass is how "multi-agent debate helps" became "heterogeneity
   helps; same-model debate is overvalued.")

## Sources

```mermaid
flowchart LR
    A["llm-council, PoLL, 2502.08788"] --> L["Panel and diversity ladder"]
    B["DIV-SE, Dipper"] --> V["Rung 3: varied prompts"]
    C["G-Eval"] --> M["Metrics before grades"]
    D["MT-Bench, 2406.07791, judges survey"] --> X["Bias rules"]
    E["Du et al., 2310.01798"] --> R["Rounds with outside feedback"]
```

| Source | Finding → rule |
| --- | --- |
| [karpathy/llm-council](https://github.com/karpathy/llm-council) | Independent answers, anonymized peer review, chairman synthesis → the panel shape |
| [PoLL, arXiv:2404.18796](https://arxiv.org/abs/2404.18796) | A jury of 3 models from 3 families beats a single frontier judge, ~7× cheaper; judges favor their own lineage → the diversity ladder |
| [arXiv:2502.08788](https://arxiv.org/pdf/2502.08788) | Same-model debate is overvalued; gains come from heterogeneity → never three copies of one model |
| [DIV-SE, arXiv:2310.07088](https://arxiv.org/abs/2310.07088) | Diverse prompts beat repeated sampling → rung 3 |
| [Dipper, arXiv:2412.15238](https://arxiv.org/html/2412.15238v1) | Prompt-varied parallel instances outperform repeated calls → vary ordering, framing, persona |
| [G-Eval, arXiv:2303.16634](https://arxiv.org/abs/2303.16634) | Criteria + generated evaluation steps before scoring align with humans → metrics first |
| [MT-Bench, arXiv:2306.05685](https://arxiv.org/pdf/2306.05685) | Position, verbosity, self-enhancement biases measured → both orders, blind authorship |
| [arXiv:2406.07791](https://arxiv.org/html/2406.07791v1) | Position bias is systematic → both orders or independent scoring |
| [LLMs-as-judges survey, arXiv:2412.05579](https://arxiv.org/pdf/2412.05579) | Bias catalog and mitigations → the bias rules as a set |
| [Du et al., arXiv:2305.14325](https://arxiv.org/abs/2305.14325) | Multi-agent debate improves factuality via rounds of external input → the rounds protocol |
| [arXiv:2310.01798](https://arxiv.org/abs/2310.01798) | Intrinsic self-correction fails; improvement needs external feedback → implementer fixes, judges never edit |
