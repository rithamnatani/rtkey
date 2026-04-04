# Default Weight Findings

This note explains the current `examples/config/default.toml` tuning pass.

The goal was not to make the score equal raw benchmark milliseconds. The goal was to use the benchmark to get the family ordering right, then compress and reshape that evidence so it behaves sensibly on real corpora instead of on spam drills.

## Method

1. Use the physical benchmark in `data/combo_results.json`.
2. Re-classify the measured pairs and redirects into the same bucket prefixes that `rtkey` uses.
3. Use robust means rather than raw means, because the benchmark has many obvious outliers.
4. Trust family ordering more than exact magnitude.
5. Downscale redirect and stretch evidence, because repeating the same trigram or row-jump pattern exaggerates the real typing cost.

## Bigram Anchors

These were the main benchmark anchors:

| Family                   | Robust mean |
| ------------------------ | ----------: |
| ordinary alternation     |    256.9 ms |
| inroll                   |    245.2 ms |
| outroll                  |    316.1 ms |
| same-row adjacent finger |    292.3 ms |
| lateral stretch          |    254.8 ms |
| scissor half             |    301.8 ms |
| scissor full             |    401.6 ms |
| outer same-finger plain  |    506.2 ms |
| inner same-finger plain  |    437.3 ms |
| outer same-finger 2u     |    653.8 ms |
| inner same-finger 2u     |    480.9 ms |

## Main Findings

### Same-finger

- Outer plain SFB was about `68.9 ms` slower than inner plain SFB.
- Outer 2u SFB was about `172.9 ms` slower than inner 2u SFB.
- Outer SFB travel was a huge penalty: about `147.6 ms` on top of outer plain.
- Outer plain **reach** SFB (`590.6 ms`) was much worse than outer plain **curl** SFB (`420.8 ms`).
- Inner plain reach/curl were close enough that they only deserve a light split.

Config consequence:

- Outer same-finger work now gets a stronger split from inner.
- Outer reach SFB is treated as one of the worst recurring bigram families.
- Skipgram weights stayed conservative because this benchmark measured adjacent combos, not skipgrams directly.

### Rolls and Row-Change Rolls

There was also a lot of useful bigram structure outside same-finger and scissors.

Base roll direction:

| Family  | Robust mean |
| ------- | ----------: |
| inroll  |    260.1 ms |
| outroll |    303.9 ms |

So the broad in-vs-out split is real, but it hides a lot.

Some exact finger-pair roll families were consistently better:

| Roll family                     | Robust mean |
| ------------------------------- | ----------: |
| `left_ring-left_index` inroll   |    225.0 ms |
| `left_middle-left_index` inroll |    230.2 ms |
| `left_pinky-left_index` inroll  |    235.3 ms |
| `left_ring-left_pinky` outroll  |    509.9 ms |
| `right_ring-right_pinky` inroll |    477.0 ms |

So "a roll" is not one thing. Outer-pair rolls can get ugly very fast, while some longer inroll spans were still fine.

For row-changing rolls, direction mattered more than a naive concordant/discordant reading:

- many **upward** left-hand inrolls were good
- many **downward** left-hand outrolls were mediocre to bad
- `left_ring-left_pinky` was ugly in almost every form

This reinforces the idea that finger pair and row direction should often outrank the bare in/out label.

Config consequence:

- strong left inroll families like `left_ring-left_index` and `left_middle-left_index` now get a small extra reward
- `left_ring-left_pinky` no longer gets treated like a harmless roll just because it matches the finger-order definition
- bad outer outrolls can now go neutral or negative instead of staying slightly positive by default
- the same judgments are now mirrored onto the right hand unless we get strong evidence otherwise

### Scissors

Broad ordering was clear:

- full scissors are much worse than half scissors
- curl scissors are worse than reach scissors
- outer scissors are much worse than inner scissors

The interesting part was the direction/concordance split, but the old wording was too sloppy.

The current code labels a row-changing bigram as:

- `reach` when the second key is higher than the first key
- `curl` when the second key is lower than the first key

For scissors that is only a **transition-direction label**. It does **not** mean both fingers are literally performing a pure reach or a pure curl. In a real scissor, one finger is usually getting the "bad" part of the motion and the other finger is compensating.

So the better interpretation is:

- `reach` = upward transition
- `curl` = downward transition

Likewise, concordant/discordant should be read using the hand model in `physical_specs.md`, not as a generic "longer finger stretches farther" rule. Middle/ring have more top-row bias, pinky has more bottom-row bias, and index is close to neutral.

With that framing, the measured split was:

| Family                | Robust mean |
| --------------------- | ----------: |
| half reach concordant |    260.7 ms |
| half reach discordant |    332.9 ms |
| half curl concordant  |    380.8 ms |
| half curl discordant  |    261.3 ms |
| full reach concordant |    353.1 ms |
| full reach discordant |    384.5 ms |
| full curl concordant  |    485.0 ms |
| full curl discordant  |    388.8 ms |

This means `concordant` is not a universal "good" label under this anatomy. Direction and exact finger pair matter more. In practice:

- downward outer scissors are a major warning sign
- `half reach concordant` is often tolerable
- `left_ring-left_pinky` remains especially ugly and got explicit overrides
- the old idea of a dedicated "quarter scissor" bucket does not look necessary yet; most of those motions seem better described by ordinary row-change and finger-pair effects

That lines up with the repo docs in one limited sense: different fingers clearly do not share the same row bias. But the benchmark also suggests a second effect that the current docs understate: **downward extension/collapse can still be worse than expected**, especially when the bad finger pair is already outer-heavy.

### Same-row adjacent finger

The benchmark says same-row adjacent motion is not one thing:

- `left_ring-left_pinky` was much worse than the better index-middle same-row pairs
- outer same-row pairs should not get a blanket reward just because they are same-row

Config consequence:

- category weight was reduced toward neutral
- a few outer same-row pairs now lose their old mild reward

### Redirects

Redirect drills were very expensive in the benchmark, but they were also the least trustworthy to transfer one-to-one because they were measured as repeated trigram spam.

Still, the ordering was useful:

| Redirect base family | Robust mean |
| -------------------- | ----------: |
| inner_to_inner       |    645.7 ms |
| inner_to_outer       |    671.1 ms |
| outer_to_inner       |    705.8 ms |
| outer_to_outer       |    753.2 ms |

Role and involvement also mattered:

- pinky involvement was worst
- ring involvement was next worst
- pinky pivot was bad
- ping-pong redirects were materially faster than non-ping-pong redirects

The apparent "ring pivot is best" result was mostly bait.

Conditioning the data made that pretty clear:

- `left_ring` pivot overall: `621.7 ms`
- but ring-pivot cases were almost all **non-pinky** and often structurally simpler
- `left_index` pivot jumped from `620.5 ms` without pinky involvement to `745.3 ms` with pinky involvement
- `left_middle` pivot jumped from `581.1 ms` without pinky involvement to `744.1 ms` with pinky involvement

So the safer read is:

- pinky participation is doing a lot of the damage
- ping-pong vs unique redirect structure also matters
- pivot finger alone is not a stable severity signal unless you condition on who else is present

Config consequence:

- redirect base penalties were kept moderate rather than extreme
- direction now has a full severity ladder on both hands
- pinky/ring involvement still carry penalties
- pivot-role weights should stay mild; involvement matters more than who happened to sit in the middle
- ping-pong remains a partial refund, not a free pass

### Gap Row-Change Rolls

Your answers pushed one more structural change: row-changing motions like `sr` / `rs` should not be hidden inside generic row-change rolls forever.

They are not as structurally extreme as true adjacent-finger scissors, but they also do not behave like ordinary comfortable rolls. The benchmark split was mixed:

| Family | Robust mean |
| --- | ---: |
| all gap row-change motions | 271.3 ms |
| inward versions | 244.4 ms |
| outward versions | 297.7 ms |
| concordant upward | 238.0 ms |
| concordant downward | 318.8 ms |
| discordant upward | 285.2 ms |
| discordant downward | 234.7 ms |

So the bucket should be light by default and then sharpened with exact pair overrides. That matches the subjective answers better than a huge family-wide penalty.

In practice:

- `sr` / `rs` deserve inspection as their own family
- `left_middle-left_pinky` variants are much nastier than the family average
- `left_ring-left_index` is awkward enough to deserve a real penalty, but not enough to be treated like a full outer scissor

## Weight Formula Heuristic

There is no single exact conversion from milliseconds to score weight. The working heuristic was:

- use benchmark ms to decide **ordering**
- use rough `40-60 ms` steps to justify moving one scoring tier up or down for bigrams
- compress trigram-drill evidence much harder than bigram evidence
- keep the absolute weights in the same rough scale as the old config so normal corpus scoring still behaves sanely

In other words, the benchmark sets the skeleton, and comfort/common-sense still shape the flesh.

## Things We Still Do Not Know Well

- Skipgram severity still relies mostly on inference from adjacent same-finger timings.
- Right-hand redirect subtypes are mirrored from left-hand evidence where the measured data was thin.
- The current taxonomy has no dedicated "quarter scissor" bucket, and that now looks fine for the moment. Motions like `sr` seem better represented through the existing row-change, roll, and adjacent-finger overlaps.
- A small dedicated gap-row-change bucket now makes sense, but it should stay lighter than true scissor buckets.
- Some especially ugly pairs are probably better modeled as geometry-specific outliers than as universal family truths.

## Current Practical Interpretation

The tuned config should now behave more like this:

- outer pinky/ring disasters get separated from ordinary same-hand motion more clearly
- full curl scissors stop getting blended together with merely mediocre half scissors
- redirects are still bad, but not so bad that they drown out everything else
- same-row adjacent motion is no longer assumed to be automatically good

This should be treated as a stronger starting point, not a final theory.

## Questions To Test Next

These are phrased as concrete comparisons instead of abstract theory questions.

- Is `ar` actually better than `ac`, or do they feel basically the same?

ac is slightly better

- Is `v` actually easier than `r` on the same finger for the left index, or is that only true in repeated drills?

v is slightly better

- For left ring, is `w` really easier than `z`, or does the benchmark overstate top-row comfort?

w and z are pretty similar, but z messes with the other fingers more, so w is better

- For left pinky, is `a->q` worse than `a->shift`, and by how much?

no its basically the same, maybe 1% difference, but shift is a better key then q because zw can be pressed while shift is pressed but q then z is a nightmare

- For left ring-left-pinky row changes, is `sa` meaningfully better than `ws`, `zs`, or `wz`?

yes, sa is awkward, but it could get better with practice, ws is sfb and is hard capped in speed

- Are `sd` and `ds` materially different, or are they close enough to treat as one family?

maybe sd is like 4% better

- Are `sr` and `rs` really just ordinary row-changing rolls, or do they deserve a special bucket after all?

i think they do, because sr is way worse then wr. zr is even worse, i think these can be called gap scissors or something, but ae is not that bad, likely due to staring position of ring vs pinky

- Are `dc` and `de` similar enough that the current upward/downward split is too coarse?

dc id middle>index and de is middle sfb, dc is way better

- Is `fr` worse than `fc`, or does top-vs-bottom on index mostly wash out in real typing?

pretty much same, both sfbs

- For redirects, is `asa` easier mainly because it is ping-pong, mainly because it avoids pinky-ring mixing, or both?

the ping pong makes it slightly easier to perform

- Is `sds` a good proxy for non-ping-pong redirects, or is it still too drill-specific to trust?

is sds not a ping pong? ring > middle > ring

- For outer redirects, is `ada` meaningfully better than `asa`, or is that distinction mostly noise?

noise

- Does a left ring pivot stay "good" once you compare only cases with the same non-pivot fingers?

fsf and fdf are pretty much same, fsd fad pretty much same, i dont think ring is a "good" pivot, i dont think pivot really matters, finger involvement, but i think weak fingers are better pre pivot then post pivot? check with data, not too sure

- Are right-hand ring-pinky redirects actually as bad as the left-hand ones once we collect more data?

yea assume both hands are same, there may be slight differences but thats overcomplicating things, and collecting the data makes my fingers hurt

- For same-row adjacent motion, is `kl` actually good, or just less bad than `as` / `sa`?

idk what that means, but kl is much better then as/sa, its index>middle vs pinky>ring, dont look at the right hand data too much as definitive
