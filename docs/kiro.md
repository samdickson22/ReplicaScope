# Kiro Powers — how Kiro shaped ReplicaScope

ReplicaScope is a spec-first build. Every executable file in this repo
traces back to a `.kiro/` artifact: a spec that names its invariants,
steering that sets its style, a hook that fires on its change, or an
MCP server that fed Kiro the live API surface while the code was being
generated. This doc walks through the four artifact types, what each one
actually bought us, and where the project would have been worse — or
impossible — without them.

The numbers visible in the running app's "How this was built" tab
(`6 specs · 4 steering · 3 hooks · 2 MCP`) are not hand-edited; they're
emitted by `scripts/build_kiro_manifest.py` walking `.kiro/` on every
build. Add a spec, run the script, the header updates.

---

## 1. Specs — the contract that pinned the headline number

`.kiro/specs/` holds six markdown files, one per pipeline stage. Each
spec has the same shape: **Intent · Invariants · Path of execution ·
Acceptance criteria**. The acceptance criteria are not aspirational
prose; they are the literal preconditions for each spec's golden test.

Concretely, `04-pipeline.md` pins:

- 24 donors retained, ≥500 Excitatory-neuron cells per donor after
  subsampling
- `OMP_NUM_THREADS=1`, `numpy.random.seed(0)`, `sc.settings.seed=0`
- naive Wilcoxon and donor-level pseudobulk DE both run on every recipe
- the headline `delta_ratio` reproduces the frozen
  `tests/golden/mathys_expected_delta.json` value within ±5% across 3
  cold runs

That last bullet is the entire reason ReplicaScope is honest. The naive
choice would have been to hardcode "549×" (the published Murphy/Fancy/Skene
collapse) into the demo. Spec 04 made it impossible to ship that lie:
the golden test asserts the *measured* delta on a *committed* sha256-pinned
subsample. If our pipeline ever drifts away from that measured number,
CI fails. The headline RED row in the demo is therefore a number the
demo machine can actually compute, not a number we copied out of a paper.

Specs 01–06 cover paper ingestion, claim extraction, data fetch, the
Scanpy + Harmony + pseudobulk pipeline, the comparator, and the scorecard
UI. Each one was the prompt; the implementation was the reply. Without
specs, prompt-driven coding drifts: the agent fills in plausible code
and you lose the ability to say *which* invariants were intentional.

**Cheaper because of specs:** every refactor. The acceptance criteria
double as regression markers, so when a hook regenerates a test skeleton
after a spec edit, the test already knows what to assert.

---

## 2. Steering — the lens the agent reads through

`.kiro/steering/` has four documents. They are not refactored snippets
of code; they are the standing rules the agent has to obey on every
turn:

- `coding-standards.md` — Python 3.11, ruff + black, type hints on
  public surfaces, pytest required.
- `scanpy-recipe.md` — the canonical recipe (filter cells <200 genes,
  MT% <20, normalize 1e4, log1p, 2k HVG, harmonypy on donor, leiden res
  0.5). When a sub-agent codes against `pipelines/run_scanpy.py`, this
  is the recipe it has to recreate, not whatever the latest Scanpy
  tutorial happens to recommend.
- `claim-schema.md` — the JSON shape claim extraction must produce
  (scope, expected_direction enum, target_cell_type controlled
  vocabulary). This is what makes the comparator's verdict logic safe:
  every claim is structurally typed before it ever reaches a delta
  computation.
- `demo-mode-policy.md` — what `DEMO_MODE=1` flips and what it doesn't.
  The banner copy is verbatim-pinned and unit-tested. The Scanpy
  pipeline runs live in *both* modes — demo mode short-circuits I/O,
  never the load-bearing math. This policy is the reason a judge can
  watch the pipeline run in 12 seconds without us cheating.

**Cheaper because of steering:** model parallelism. Multiple sub-agents
working on different files all answer to the same recipe and the same
schema, so we never had to reconcile two versions of "what does a claim
look like?".

---

## 3. Hooks — the automation that keeps specs and code aligned

`.kiro/hooks/` has three hooks. Each one closes a feedback loop that
would otherwise rot the project:

- `on-spec-change-regen-tests.md` — when any file under `.kiro/specs/`
  changes, regenerate the matching `tests/golden/*.json` skeleton with
  a TODO marker. This is what made the spec-first workflow stick: we
  could never edit a spec without immediately seeing the test that
  needed updating.
- `on-pipeline-merge-update-manifest.md` — when `pipelines/run_scanpy.py`
  changes, rerun `scripts/build_kiro_manifest.py` so the "How this was
  built" tab counts stay live. This kept the in-app Kiro tab honest;
  there is no scenario where the tab claims "6 specs" but the disk has
  five.
- `on-pdf-add-seed-cache.md` — when a new PDF lands under `data/papers/`,
  enqueue `make seed-cache PAPER=<file>`. This made the demo seedable
  with one drop, no manual cache-priming step.

**Impossible without hooks:** the live manifest. Without a hook
regenerating the manifest on pipeline change, the Kiro tab counts would
drift the moment anyone added a stage, and the judge would see a number
that didn't match the directory. With the hook, the tab is structurally
prevented from lying.

---

## 4. MCP — the live API surface during code generation

`.kiro/mcp/` has two MCP server definitions:

- `geo-mcp.json` — exposes `geo_lookup(accession)`,
  `geo_metadata(accession)`, `geo_download(accession, dest)`. Wraps
  GEOparse + pysradb. This is the surface the data-fetch sub-agent
  reached for; it never hallucinated a GEO field name because the MCP
  server told it the real shape.
- `scanpy-docs-mcp.json` — exposes `scanpy_search(query)` and
  `scanpy_recipe_excerpt(stage)` against a local Scanpy docs index.
  This is what kept the pipeline code on the rails of the actual
  Scanpy 1.10 API instead of drifting toward the older 1.8/1.9 idioms
  in the agent's training data.

These are **build-time** services — they fed the agent during code
generation, they are not deployed at runtime. The runtime app is two
processes (FastAPI + Dash) and nothing else.

**Cheaper because of MCP:** the agent never had to guess a Scanpy
function signature. Every recipe stage was generated against the docs
that ship with the version we pinned, so we landed at green tests on
the first compile.

---

## 5. The vibe-coded layer

Not everything was specced. The editorial visual design — the cream
palette, the Newsreader display serif, the Kiro purple `#9046ff` accent
under the **R** in the logo, the "Volume 01 · Issue 03" tagline, the
RED-row pulse on the headline finding — was iterated at the keyboard
without a spec. This is the part where the agent and the human collab'd
freehand: write a layout, screenshot it, review, redo. Five iterations.

The reason the rest of the app *could* be vibe-coded on top is that the
specs/steering/hooks already nailed down the load-bearing surfaces. We
weren't simultaneously deciding what counts as a verdict and what color
the verdict pill should be; the verdict logic was specced, so the color
was free to be a design call.

---

## 6. Why this matters for replication

Spec drift is silent rot. The reproducibility crisis in single-cell
biology is, at its core, a spec drift problem: papers describe a
recipe, the public code implements a slightly different recipe, the
public data is a subsample of a different version, and the published
number is computed against none of them. By treating `.kiro/specs/` as
load-bearing and exposing them in the demo, ReplicaScope answers the
only question that matters at review time: **is this what they actually
built?** The judge doesn't have to take our word for it; they can click
the tab.

That same posture is what we want for the papers we audit. ReplicaScope
is the artifact of building the tool the way we wish biology built the
tool.
