# rtkey

`rtkey` is a Python-first keyboard layout analyzer for existing layouts. It loads a layout, loads a corpus, computes compact layout stats plus a detailed bucket breakdown, and prints an inspectable report.

## Run It

Use the source tree directly:

```powershell
$env:UV_CACHE_DIR = "$PWD/.uv-cache"
$env:PYTHONPATH = "$PWD/src"
```

Then run commands like:

```powershell
uv run --no-project python -m rtkey.cli analyze
uv run --no-project python -m rtkey.cli analyze rain
uv run --no-project python -m rtkey.cli analyze gallium --corpus e6000
uv run --no-project python -m rtkey.cli analyze whorf --corpus wiki --verbose
uv run --no-project python -m rtkey.cli gen rain "asdf jkl;"
uv run --no-project python -m rtkey.cli show-layout rain
uv run --no-project python -m rtkey.cli show-corpus --corpus e6000
uv run --no-project python -m rtkey.cli report semimak --corpus e6000 --format json
```

For shorter Windows commands, use the repo-local wrappers:

```powershell
.\rk.ps1 analyze
.\rk.ps1 top --corpus mixed
.\rktest.ps1
```

These prefer the local `.venv` Python with `PYTHONPATH=src`, and fall back to `uv` with the repo-local cache.

## Defaults

If you do not pass anything:

- layout: [qwerty.toml](/c:/Users/Admin/projects/rtkey/examples/layouts/qwerty.toml)
- corpus: [mixed.txt](/c:/Users/Admin/projects/rtkey/examples/corpora/mixed.txt)
- config: [default.toml](/c:/Users/Admin/projects/rtkey/examples/config/default.toml)

If you pass just a file name, `rtkey` looks in:

- `examples/layouts`
- `examples/corpora`
- `examples/config`

Bare names are resolved automatically, so `rain`, `mixed`, and `default` work without `.toml` / `.txt`.

If you pass an existing full path or explicit relative path, that path is used directly.

## Commands

`show-layout [layout]`

- validates a layout
- prints the character rows and physical finger assignments

`show-corpus [--corpus ...] [--config ...]`

- validates a corpus
- prints top-level n-gram counts and top items

`analyze [layout] [--corpus ...] [--config ...] [--verbose]`

- prints the compact text report
- `--verbose` adds debug info, category breakdowns, and exact bucket stats

`gen [layout] [locked] [--corpus ...] [--config ...] [--steps N] [--restarts N] [--trigram-precision N] [--seed N]`

- runs simulated annealing plus a final greedy cleanup pass
- starts from the input layout and keeps any locked characters on their current keys
- prints the top 3 generated layouts by analyzer score
- `locked` is a compact character string like `"asdf jkl;"`
- `--pins` is also available if you want to avoid positional ambiguity
- search uses the top supported trigrams during annealing, then exact-rescores the finalists
- symbol-only generation layers are supported; use `·` as a movable blank token
- symbol-only generation filters the corpus down to the layer's own characters so digits and symbols can participate in search

`report [layout] [--corpus ...] [--config ...] [--format text|json] [--verbose]`

- same analysis pipeline
- text or JSON output

## Layout Format

Layouts use a paste-friendly text block:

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

- one token per physical key
- `_` or `-` means empty
- `·` is a movable blank token for symbol-only generation layers
- letters must be lowercase
- printable symbols are allowed
- analyzer layouts assign exactly 26 letters; generator-only symbol layers may assign no letters

## Included Layouts

Current examples in [examples/layouts](/c:/Users/Admin/projects/rtkey/examples/layouts):

- `qwerty`
- `dvorak`
- `rain`
- `sturdy`
- `strdy`
- `canary`
- `gallium`
- `semimak`
- `mtgap`
- `apt`
- `recurva`
- `nerps`
- `whorf`
- `colemak`

Source notes:

- `apt` uses the `aptv3` variant from Oxey
- `mtgap` uses `mtgap30`
- `strdy` is an alias file for `sturdy`

## Corpora

Current examples in [examples/corpora](/c:/Users/Admin/projects/rtkey/examples/corpora):

- `e2000.txt`
- `e4000.txt`
- `e6000.txt`
- `wiki.txt`
- `social.txt`
- language-specific/sample corpora like `python.txt`, `cpp.txt`, `js.txt`

Important behavior:

- corpora are tokenized into alphabetic words
- n-grams are built within words, not across word boundaries
- non-letters break n-grams instead of being silently removed and concatenated through

That fix matters a lot for word-list corpora like `e4000` / `e6000`.

## Output

Default `analyze` output includes:

- layout name and score
- corpus name and coverage
- a frequency heatmap of the layout itself
- compact stats:
- `Alt`
- `Rol`
- `One`
- `Rtl`
- `Red`
- `SFB`
- `SFS`
- `SSc`
- `Scr`
- `LSB`
- `Spc`
- finger usage
- hand usage

`--verbose` additionally includes:

- repeat bigram / skipgram / trigram debug percentages
- top `SFB` pairs
- top `SFS` skipgrams
- top `SFB` / `SFS` trigrams
- category breakdown
- top positive / negative buckets
- exact bucket stats

## Color Coding

The compact stat numbers are color coded from red to yellow to green.

- green means strong relative to the imported modern benchmark set
- red means weak relative to that set

The benchmark range is computed from these modern layouts on the active corpus:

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

`colemak` and `dvorak` are shipped, but excluded from the benchmark color range.

## Current Compact Stat Baseline

The compact block is intentionally aligned with Oxey/Mana-style public stats first, but `Alt` and `Rol` are pair-based in this repo.

- `Alt` is bigram-based
- `Rol` is bigram-based
- `One`, `Rtl`, and `Red` are trigram-based
- `SFB` is bigram-based
- `SFS` is skipgram-based
- `Bad Red` currently follows the Oxey-style baseline: redirects with no index involvement

The detailed bucket scorer is richer than the compact block and also tracks things like:

- same-finger movement families
- redirect roles and finger involvement
- scissors and half scissors
- same-row adjacent-finger motion
- row changes
- stretch families

## Tests

Run the test suite with:

```powershell
$env:UV_CACHE_DIR = "$PWD/.uv-cache"
$env:PYTHONPATH = "$PWD/src"
uv run --no-project python -m unittest discover -s tests -v
```

Or on Windows:

```powershell
.\rktest.ps1
```

## Project Notes

- main CLI: [src/rtkey/cli.py](/c:/Users/Admin/projects/rtkey/src/rtkey/cli.py)
- compact reporting: [src/rtkey/reporting.py](/c:/Users/Admin/projects/rtkey/src/rtkey/reporting.py)
- corpus pipeline: [src/rtkey/corpus.py](/c:/Users/Admin/projects/rtkey/src/rtkey/corpus.py)
- pattern buckets: [src/rtkey/patterns.py](/c:/Users/Admin/projects/rtkey/src/rtkey/patterns.py)
- benchmark layout range logic: [src/rtkey/benchmarks.py](/c:/Users/Admin/projects/rtkey/src/rtkey/benchmarks.py)

The old physical timing work is preserved separately under [examples/config/speed_analyzer](/c:/Users/Admin/projects/rtkey/examples/config/speed_analyzer). It is useful as evidence for weight tuning, but it is not part of the runtime analysis pipeline.
