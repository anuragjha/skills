---
name: eval-loop
description: Research-backed pointers for building an eval loop for an LLM system, agent, or MCP server. Use when designing or running an eval — planning coverage, choosing judges, grading with LLM-as-judge, structuring review rounds — or when asked how to evaluate a tool surface end to end.
---

# eval-loop

A field guide for building an eval loop: how to know what to cover, how to
run the eval, how to judge the results without fooling yourself, and how to
keep the loop improving. Every rule traces to a primary source (listed at
the end) or to an end-to-end eval of a production MCP server.

## The shape of the loop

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

One strong judge is the obvious design and the literature says it is the
wrong one.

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

**Metrics before grades.** Before reviewing, each judge derives 3–6
criteria specific to the task, stating for each what a 10 and a 5 look
like; then grades every criterion with evidence from the work, and the
overall score must follow from the criterion grades. After round 1, merge
the union of criteria into one shared rubric so later rounds are
comparable; a criterion only one judge found is a finding in itself.

**Bias rules, at every rung:**

- Blind the authorship — never tell a judge who or what produced the work.
- Substance over style — stylistic fluency is the dominant judge bias on
  current models, ahead of position.
- Both orders for any pairwise comparison, or score independently.
- No cross-talk within a round.
- No invented scores: a judge that gives none is recorded as `no score`.
- A split vote is signal — surface it, never average it away.

## Rounds: where improvement comes from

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
