# AGENTS

This file is for contributors and coding agents working in this repo. It describes the current technical shape of `rtkey`, where the important logic lives, and how the support folders fit into the project.

## Purpose

`rtkey` is a Python-first keyboard layout analyzer.

Current scope:

- load an existing layout
- load a corpus
- compute corpus-driven layout statistics
- score and explain those statistics
- print a compact report plus optional verbose/debug detail

Current non-goals:

- layout generation
- optimization search
- integrated TUI
- direct use of the physical timing benchmark at runtime

## Run Model

Use the source tree directly:

```powershell
$env:UV_CACHE_DIR = "$PWD/.uv-cache"
$env:PYTHONPATH = "$PWD/src"
uv run --no-project python -m rtkey.cli analyze
```

Or on Windows, prefer the repo-local wrappers:

```powershell
.\rk.ps1 analyze
.\rktest.ps1
```

These use the local `.venv` Python with `PYTHONPATH=src`, and only fall back to `uv` if needed. Do not assume the installed `.venv` entrypoint is current.

Current CLI behavior:

- default layout is `qwerty`
- default corpus is `mixed`
- default config is `default`
- bare names like `rain`, `mixed`, and `default` resolve automatically without file extensions

## Key Source Files

- [src/rtkey/cli.py](/c:/Users/Admin/projects/rtkey/src/rtkey/cli.py)
  - CLI entrypoint
  - path resolution and default file behavior

- [src/rtkey/layouts.py](/c:/Users/Admin/projects/rtkey/src/rtkey/layouts.py)
  - layout parsing
  - paste-friendly `[positions].keys` format

- [src/rtkey/geometry.py](/c:/Users/Admin/projects/rtkey/src/rtkey/geometry.py)
  - canonical physical key geometry
  - finger ownership of each physical position

- [src/rtkey/corpus.py](/c:/Users/Admin/projects/rtkey/src/rtkey/corpus.py)
  - corpus normalization
  - unigram / bigram / skipgram / trigram extraction
  - important: n-grams are built within alphabetic tokens, not across word boundaries

- [src/rtkey/patterns.py](/c:/Users/Admin/projects/rtkey/src/rtkey/patterns.py)
  - bucket classification for scoring
  - bigram, skipgram, and trigram movement families

- [src/rtkey/analyzer.py](/c:/Users/Admin/projects/rtkey/src/rtkey/analyzer.py)
  - main scoring pipeline
  - accumulates weighted bucket contributions

- [src/rtkey/reporting.py](/c:/Users/Admin/projects/rtkey/src/rtkey/reporting.py)
  - compact report
  - verbose report
  - compact stat definitions currently live here

- [src/rtkey/benchmarks.py](/c:/Users/Admin/projects/rtkey/src/rtkey/benchmarks.py)
  - modern-layout comparison set
  - min/max ranges used for red/yellow/green stat coloring

- [src/rtkey/config.py](/c:/Users/Admin/projects/rtkey/src/rtkey/config.py)
  - config loading
  - embedded fallback defaults

- [examples/config/default.toml](/c:/Users/Admin/projects/rtkey/examples/config/default.toml)
  - main editable scoring config

## Data Model Notes

The analyzer is split conceptually into:

- `Layout`
  - name
  - geometry id
  - physical position -> character
  - letter -> physical position

- `CorpusStats`
  - normalized text
  - unigrams
  - bigrams
  - skipgrams keyed by distance
  - trigrams

- `AnalysisResult`
  - total score
  - category scores
  - exact buckets
  - finger usage
  - hand usage
  - corpus coverage

## Geometry Assumptions

The current baseline geometry is the repo’s WADF-style wide/angle model.

Important details:

- the physical geometry is fixed in [geometry.py](/c:/Users/Admin/projects/rtkey/src/rtkey/geometry.py)
- layout files assign characters onto that geometry
- the compact report assumes this geometry when classifying movement families

The analyzer currently supports a single canonical geometry well. Additional geometries should be added deliberately rather than by weakening the current assumptions.

## Layout Format

Use the text-block format:

```toml
name = "Rain"
geometry = "wadf_wide_angle_v1"

[positions]
keys = """
f d l g v   q r u o ,
s t h c y   j n e a i
z k m p w   x b ; ' .
"""
```

Rules:

- one printable token per physical position
- `_` and `-` mean empty
- symbols are allowed
- letters must be lowercase
- exactly 26 letters must be assigned

## Corpus Assumptions

This is one of the most important implementation details.

The corpus pipeline:

- lowercases text
- splits text into alphabetic tokens
- counts n-grams only inside those tokens

That means:

- punctuation and whitespace break n-grams
- word-list corpora like `e4000.txt` and `e6000.txt` do not create fake cross-word pairs

If this behavior changes, compact stats like `SFB` and `SFS` can move a lot.

## Compact Stats Baseline

The compact report is intentionally aligned to Oxey/Mana-style public stats first.

Current headline stats:

- `Alt`
- `Rol`
- `One`
- `Rtl`
- `Red`
- `SFB`
- `SFS`
- `Srs`
- `HSr`

Current baseline meaning:

- `Alt`, `Rol`, `One`, `Rtl`, `Red` are trigram-based
- `SFB` is bigram-based
- `SFS` is skipgram-based
- `Bad Red` currently means redirect with no index involvement

Important:

- compact stats are not the same thing as the detailed bucket scorer
- the bucket scorer is more granular and includes richer movement families

## Reference Alignment

Two external analyzers were cloned for definition-checking:

- [/.external/oxeylyzer](/c:/Users/Admin/projects/rtkey/.external/oxeylyzer)
- [/.external/mana2](/c:/Users/Admin/projects/rtkey/.external/mana2)

These are reference codebases, not runtime dependencies.

They were used to verify:

- `SFB` headline should be bigram-based
- `SFS` headline should be skipgram-based
- `Alt` / rolls / redirects should be trigram-based
- Oxey-style `Bad Redirect` is narrower than a generic outer-finger heuristic

If future work changes compact definitions, compare against these references before assuming the old behavior was wrong.

## `.external`

[.external](/c:/Users/Admin/projects/rtkey/.external) contains cloned third-party repos used for study and comparison.

Current contents:

- [/.external/oxeylyzer](/c:/Users/Admin/projects/rtkey/.external/oxeylyzer)
  - Rust project
  - source for Oxey-style public stat definitions
  - also contains layout files under `static/layouts`

- [/.external/mana2](/c:/Users/Admin/projects/rtkey/.external/mana2)
  - Go project
  - source for Mana stat definitions and layout examples

How to treat this folder:

- read-only reference material unless explicitly working on import/sync tasks
- do not add runtime imports from these projects
- do not assume their file formats match ours directly

## `speed_analyzer`

[examples/config/speed_analyzer](/c:/Users/Admin/projects/rtkey/examples/config/speed_analyzer) is not the main analyzer.

It is a separate physical timing benchmark workspace.

What it contains:

- raw measured combo timing data in `data/`
- [movement_benchmark.py](/c:/Users/Admin/projects/rtkey/examples/config/speed_analyzer/movement_benchmark.py)
  - standalone script that analyzes benchmark timings
- generated reports when the script is run:
  - [movement_benchmark_report.md](/c:/Users/Admin/projects/rtkey/examples/config/speed_analyzer/movement_benchmark_report.md)
  - [movement_benchmark_report.json](/c:/Users/Admin/projects/rtkey/examples/config/speed_analyzer/movement_benchmark_report.json)

How to treat it:

- use it as evidence for starting weights and movement-family intuition
- do not treat it as the source of compact stat definitions
- do not merge it into the runtime analysis pipeline unless that is a deliberate architecture change

## `docs`

[docs](/c:/Users/Admin/projects/rtkey/docs) contains repo-specific ergonomic reference material.

Current contents:

- [physical_specs.md](/c:/Users/Admin/projects/rtkey/docs/physical_specs.md)
  - hand anatomy
  - key unit assumptions
  - reach asymmetry
  - customized comfort model assumptions

- [terminology.md](/c:/Users/Admin/projects/rtkey/docs/terminology.md)
  - repo vocabulary and movement naming

These docs matter because the repo’s geometry and comfort opinions are not generic. If a movement rule or weight seems unusual, check `docs/` before “simplifying” it away.

## Imported Layouts

The repo includes imported reference layouts in [examples/layouts](/c:/Users/Admin/projects/rtkey/examples/layouts).

Modern benchmark set currently used for stat coloring:

- `rain`
- `sturdy`
- `canary`
- `gallium`
- `semimak`
- `mtgap`
- `apt`
- `recurva`
- `nerps`
- `whorf`

Shipped but excluded from the benchmark color range:

- `colemak`
- `dvorak`

## Testing

Run:

```powershell
$env:UV_CACHE_DIR = "$PWD/.uv-cache"
$env:PYTHONPATH = "$PWD/src"
uv run --no-project python -m unittest discover -s tests -v
```

Important tests currently cover:

- layout parsing
- corpus boundary behavior
- compact stat sanity
- repeat exclusions
- example layout validity

## Editing Guidance

If you change compact stats:

1. update [spec.md](/c:/Users/Admin/projects/rtkey/spec.md)
2. update [reporting.py](/c:/Users/Admin/projects/rtkey/src/rtkey/reporting.py)
3. update tests
4. compare against external references if the goal is compatibility

If you change corpus behavior:

1. check [corpus.py](/c:/Users/Admin/projects/rtkey/src/rtkey/corpus.py)
2. re-check `SFB` / `SFS` values on `rain + e6000`
3. update [test_corpus.py](/c:/Users/Admin/projects/rtkey/tests/test_corpus.py)

If you change geometry:

1. check [geometry.py](/c:/Users/Admin/projects/rtkey/src/rtkey/geometry.py)
2. verify example layouts still parse
3. re-check the compact stats, because geometry changes can shift everything

## Current Reality

This repo is currently strongest as:

- a corpus-driven analyzer
- a compact-stat explorer
- a scoring sandbox with inspectable buckets

It is not yet a final generator or a definitive ergonomic engine. Treat the code as a solid analysis foundation with deliberate reference alignment, not as finished theory.
