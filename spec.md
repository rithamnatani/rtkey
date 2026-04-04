# Keyboard Analyzer Spec

## Goal

Build a keyboard analyzer in phases:

1. **CLI first**
2. **C++ engine second**
3. **TUI third**

The analyzer should first be able to **analyze existing layouts**. Layout **generation/optimization comes after** analysis is solid.

## Phase Order

### Phase 1: CLI

The first version should let a user:

- load a layout
- load a corpus
- analyze the layout
- view a score breakdown
- inspect specific patterns and stats
- compare two layouts
- export results

Only after this works well should layout generation be added.

### Phase 2: C++

Once the scoring model is stable, move the hot path into C++ for speed.

Python should still own:

- file loading
- config loading
- orchestration
- reporting
- CLI behavior

C++ should own:

- scoring
- pattern classification
- fast re-scoring
- later, optimization hot paths

### Phase 3: TUI

The TUI comes last and should sit on top of the same analyzer used by the CLI.

It should not require rewriting the scoring system.

---

# Core Product Requirements

## 1. Analyze existing layouts first

The first milestone is not layout generation. It is:

- accurate analysis
- detailed breakdowns
- trustworthy stats
- easy inspection of why a layout scored the way it did

Generation should only come after the analysis model feels correct and configurable.

## 2. Highly configurable scoring

The analyzer must support very fine-grained scoring control.

This means weights should not just exist for broad categories like:

- inroll
- outroll
- redirect
- same-finger bigram

It should also support narrower cases like:

- pinky-ring inroll
- ring-middle inroll
- middle-ring outroll
- index-middle redirect
- same-finger bigrams by finger
- same-finger skips by finger and skip distance
- penalties that depend on exact finger combinations

The config will likely be large, and that is acceptable. Large config is a feature, not a problem.

## 3. Detailed stats and inspectability

Users should be able to see:

- total score
- category breakdown
- finger usage
- hand usage
- same-finger stats
- roll stats
- redirect stats
- stretch/scissor stats
- exact counts/frequencies for each subcategory

The analyzer should make it easy to answer questions like:

- how much of the score comes from left ring–middle inrolls?
- how many right pinky same-finger skips are there?
- which trigram classes are helping or hurting most?
- which exact finger combinations are overrepresented?

## 4. Corpus-driven analysis

The analyzer should score layouts based on corpus frequencies.

It should support:

- unigrams
- bigrams
- skipgrams
- trigrams

The corpus pipeline should be reliable and configurable, since scoring quality depends on it.

Current corpus baseline:

- lowercase alphabetic characters
- preserve printable non-whitespace, non-digit symbols such as `'`, `,`, `.`, `/`, `;`
- split tokens on whitespace and digits
- count n-grams only within those tokens

---

# Config Philosophy

The config should be designed around **control**, not minimalism.

It should be expected to contain:

- broad category weights
- per-finger weights
- per-finger-pair weights
- per-pattern weights
- finger usage thresholds
- geometric penalties
- corpus/normalization rules

This should allow both:

- simple default use
- very detailed personal tuning

A default config can be small, but the full config format should allow a lot of detail.

---

# Compact Stats Definitions

The analyzer should expose a compact stat block modeled after the common Genkey / Oxey-style layout stat summary.

Baseline trigram definitions should follow Genkey:

- rolls are trigrams with 2 non-same-finger keys on one hand and 1 key on the other hand
- alternation is a trigram where each key switches hands
- redirects are trigrams where all keys are on one hand, but the finger direction changes
- onehands are trigrams where all keys are on one hand and the direction stays consistent

Reference definition source for the baseline categories:

- Genkey docs: rolls / alternation / redirects / onehands

## Finger Numbering

The compact stat definitions should use this finger numbering:

- `0 1 2 3 4 5 6 7`
- `0 = left pinky`
- `1 = left ring`
- `2 = left middle`
- `3 = left index`
- `4 = right index`
- `5 = right middle`
- `6 = right ring`
- `7 = right pinky`

Inward and outward should be defined by this absolute ordering:

- inward means moving toward the center:
  - lower number to higher number
- outward means moving away from the center:
  - higher number to lower number

Examples:

- `0 -> 1 -> 2 -> 3` is inward
- `7 -> 6 -> 5 -> 4` is inward
- `3 -> 2 -> 1 -> 0` is outward
- `4 -> 5 -> 6 -> 7` is outward

This absolute ordering should be used consistently for:

- roll direction
- onehand direction
- redirect substats
- scissor direction

## Denominators

Compact stats must use observed corpus frequencies only.

This means:

- a bigram/trigram only affects a stat if it actually appears in the corpus
- nonexistent sequences like `xz`, `yq`, `zk` contribute nothing
- percentages are frequency-weighted over the observed n-grams, not over all theoretical combinations

Required denominators:

- bigram-based compact stats divide by total observed supported bigram frequency
- trigram-based compact stats divide by total observed supported trigram frequency

## Required Compact Stats

### Alt

`Alt` should mean:

- trigram alternation
- hand pattern `L-R-L` or `R-L-R`
- exclude same-finger-repeat trigrams from plain `Alt`; those belong under `SFS Alt`

Display:

- overall percentage only

### Rol

`Rol` should mean:

- trigram rolls
- exactly one adjacent same-hand pair plus one opposite-hand key
- the same-hand pair must not be same-finger

This covers:

- `L-L-R`
- `R-L-L`
- `L-R-R`
- `R-R-L`

Display:

- overall percentage
- `Bad` roll percentage
- inward percentage
- outward percentage

The inward/outward split must sum exactly to `Rol`.

Current custom `Bad Rol`:

- trigram rolls whose same-hand pair is a formal roll but an ergonomically sketchy outward outer pair
- this is intentionally repo-specific, not copied from Oxey

### One

`One` should mean:

- same-hand trigrams
- all 3 keys on the same hand
- monotonic finger direction
- exclude redirects
- exclude same-finger-repeat trigrams from plain `One`

Display:

- overall percentage
- inward percentage
- outward percentage

The inward/outward split must sum exactly to `One`.

### Rtl

`Rtl` should mean:

- roll-to-alt family total
- `Rol + One`

This is a summary convenience stat, not a separate primitive category.

Display:

- overall percentage
- inward percentage
- outward percentage

The inward/outward split must sum exactly to `Rtl`.

### Red

`Red` should mean:

- same-hand trigrams
- direction changes within the trigram

Baseline redirect definition should match Genkey for what counts as a redirect.

Display:

- overall redirect percentage
- `Bad` redirect percentage

Current custom `Bad Red`:

- redirect with pinky involvement, or
- redirect with heavy outer load
- this intentionally replaces the narrower Oxey-compatible "no index involvement" rule

### SFB

`SFB` should mean:

- same-finger travel family
- compact headline `SFB` should follow the reference-analyzer baseline:
  - true same-finger travel bigrams
  - normalized by total supported bigrams
- same physical key repeats should not count as true SFB travel

So:

- `aa` is not travel-SFB
- `aq` or `fr` can contribute to SFB if they are on the same finger
- `aqa` belongs to the broader same-finger family because it contains adjacent same-finger travel
- but the compact `SFB` headline itself is still a bigram stat, not a trigram stat

Repeated-key bigrams should be tracked separately if useful, but not folded into the displayed SFB percentage.

Note:

- verbose output and JSON should still expose exact same-finger bigram pair statistics
- verbose output may also expose trigram-family "contains SFB" data as a separate debug/helper stat

Display:

- overall percentage
- `Bad` subset

Current custom `Bad SFB`:

- any travel-SFB on an outer finger, or
- any 2u same-finger travel

### SFS

`SFS` should mean:

- same-finger skip trigrams
- pattern `fingerX - anything_else - fingerX`
- compact headline `SFS` should follow skipgram accounting:
  - same-finger skipgrams at distance 1
  - normalized by total supported skipgrams at distance 1
- the outer keys must be on the same finger
- repeated same-key outer pairs should not count as SFS travel
- for compatibility with Oxey/Mana, do not exclude cases just because one adjacent pair is also same-finger
- this means the baseline-compatible `SFS` headline is intentionally broad for now

So:

- `fjf` is not travel-SFS
- `aqa` is not SFS because the outer keys are the same physical key
- `qja` is SFS if `q` and `a` are on the same finger and `q != a`
- `qja` can be SFS if `q` and `a` are on the same finger and both adjacent pairs are not same-finger

Display:

- overall percentage
- `Bad` subset
- `Red` subset:
  - same-hand trigram shape
  - outer same-finger pair stays on one hand and the middle key is also on that hand
- `Alt` subset:
  - alternating trigram shape
  - outer same-finger pair stays on one hand and the middle key is on the opposite hand

The substats should sum exactly to `SFS`.

Current custom `Bad SFS`:

- same criterion as `Bad SFB`
- outer same-finger skips and 2u same-finger skips are treated as the ugly subset

### SKS

`SKS` should mean:

- skip scissors
- distance-1 skipgrams whose outer pair forms a same-hand scissor family
- include both adjacent-finger and gap-finger skip scissors
- exclude lateral stretch bigrams from this family

Display:

- overall percentage
- `Bad` subset
- `Red` subset
- `Alt` subset

The substats should sum exactly to `SKS`.

Current custom `Bad SKS`:

- adjacent-finger skip scissors use the same bad rule as `Bad Srs`
- gap skip scissors use the same bad rule as `Bad Gsr`

### Scs

`Scs` should mean:

- merged scissor total
- `Srs + Gsr`

Display:

- overall percentage
- `Bad` subset
- inward percentage
- outward percentage

This is a compact convenience stat. Detailed scissor families should still remain available in verbose output and dedicated inspection commands.

## Reference Alignment Notes

When matching Oxey/Mana/Genkey-style public stats:

- `SFB` headline should behave like a bigram stat
- `SFS` headline should behave like a skipgram stat
- `Alt`, `Rol`, `One`, `Rtl`, and `Red` should behave like trigram stats

Important nuance from Oxey:

- Oxey also has trigram-family `Sfb` / `BadSfb` buckets
- those are useful for detailed classification, but they are not the same thing as the headline bigram `SFB%`
- Oxey/Mana-compatible `SFS` is broader than the stricter "true travel only" definition we experimented with earlier

### Srs

`Srs` should mean:

- all scissor bigrams
- adjacent-finger bigrams with vertical row change

Display:

- overall percentage
- `Bad` subset
- inward percentage
- outward percentage

Current provisional `Bad Srs`:

- scissors involving ring or pinky

### HSr

`HSr` should mean:

- half scissors only
- adjacent-finger bigrams with one-row vertical separation

Display:

- overall percentage
- `Bad` subset
- inward percentage
- outward percentage

The inward/outward split must sum exactly to `HSr`.

### Gsr

`Gsr` should mean:

- gap scissors
- same-hand row-changing bigrams with a finger gap of 2

Display:

- overall percentage
- `Bad` subset
- inward percentage
- outward percentage

Current provisional `Bad Gsr`:

- gap scissors with outer-finger involvement

### Hgs

`Hgs` should mean:

- half gap scissors only
- gap scissors with one-row vertical separation

Display:

- overall percentage
- `Bad` subset
- inward percentage
- outward percentage

### LSB

`LSB` should mean:

- lateral stretch bigrams
- same-hand bigrams involving the inner index stretch columns
- reported separately from scissors even though they can overlap geometrically

Display:

- overall percentage
- `Bad` subset

Current custom `Bad LSB`:

- top-row stretch to home-row ring or pinky
- examples include `st`, `;u`, and `'u`

## Additional Stats We Should Also Track

The compact block should stay small, but the analyzer should also compute and expose more detailed related stats in verbose mode or JSON:

- `FSr` / full scissors
- same-row adjacent-finger bigrams
- lateral stretch bigrams
- row-change bigrams
- same-finger skipgrams by skip distance
- redirect role splits:
  - pre
  - pivot
  - post
- redirect finger involvement
- redirect severity estimate or predicted excess-time bucket
- repeat-key bigrams
- repeat-key trigrams
- same-hand non-roll non-redirect leftovers
- exact finger-pair roll/scissor stats
- exact finger-level SFB / SFS stats

## Consistency Requirements

The analyzer should enforce these accounting rules:

- `Rol_in + Rol_out == Rol`
- `One_in + One_out == One`
- `Rtl_in + Rtl_out == Rtl`
- `Srs_in + Srs_out == Srs`
- `HSr_in + HSr_out == HSr`
- `Gsr_in + Gsr_out == Gsr`
- `Hgs_in + Hgs_out == Hgs`
- `SFS_red + SFS_alt == SFS`
- `Scs_in + Scs_out == Scs`
- `SKS_red + SKS_alt == SKS`

If a compact stat excludes a subfamily by design, that exclusion should be explicit in the spec and in the implementation comments.

---

# Main Milestones

## Milestone 1

CLI that can analyze an existing layout and show a full breakdown.

## Milestone 2

CLI gains deeper inspection and comparison tools.

## Milestone 3

CLI adds generation/optimization after analysis is trusted.

## Milestone 4

Move scoring hot paths to C++.

## Milestone 5

Add a TUI on top of the same core system.

---

# Success Criteria

The project is on track if:

- analyzing a layout is the first thing that works well
- the scoring model is highly configurable
- stats are detailed enough to inspect very specific finger/pattern behavior
- C++ can replace the scoring engine later without changing the product shape
- the TUI is just another interface, not a rewrite
