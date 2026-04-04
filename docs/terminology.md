# Keyboard Layout Terminology

A formal reference for the classification of bigrams, awkward motions, and general ergonomic concepts.

## 1. Physical Geometry (Basic)

### 1.1 Coordinate System
Measured in **key units (Ku)**, where **1 Ku = 1.8 cm** (standard key pitch).
- **col** — horizontal position (left to right).
- **row** — vertical position (**0 = top**, **1 = home**, **2 = bottom**).

### 1.2 Physical Layout (WADF Mod)

This model assumes the **WADF (Wide Angle Double FAT)** mod, customized for an **asymmetrical** anatomical posture:

- **Wide**: The right-hand keys are shifted one column to the right, skipping the center stretch keys (`y`, `h`, `n`) to reduce inward wrist rotation.
- **Angle**: The left-hand bottom row is shifted one position to the left (fingers rest on `z`, `x`, `c` instead of being displaced by the stagger), improving hand posture.
- **Double FAT**: "Full Alpha Thumb" (FAT) principle extended to both hands. It treats non-traditional positions — **Caps Lock**, **Left/Right Shift**, and **Enter** — as available keys for alpha characters.

### 1.3 Distinct Finger Assignments

Each finger is assigned specific mechanical keys. Note that **/** is treated as a standard alpha key for classification.

| Abbr | Finger | Keys / Mechanical Positions | # Cols |
|------|--------|------------------------------|--------|
| **lp** | Left Pinky | `CapsLock`, `Q`, `A`, `LShift` | 1 |
| **lr** | Left Ring | `W`, `S`, `Z` | 1 |
| **lm** | Left Middle | `E`, `D`, `X` | 1 |
| **li** | Left Index | `R`, `F`, `C` (Home) + `T`, `G`, `V` (Stretch) | 2 |
| **ri** | Right Index | `U`, `J`, `M` (Stretch) + `I`, `K`, `,` (Home) | 2 |
| **rm** | Right Middle | `O`, `L`, `.` | 1 |
| **rr** | Right Ring | `P`, `;`, `/` | 1 |
| **rp** | Right Pinky | `[`, `'`, `Enter`, `RShift` | 1 |
| **th** | Thumbs | `Space` | - |

---

## 2. Bigram Classification

### 2.1 Primary Classes
- **Alternation**: successive keystrokes on opposite hands.
- **Same-hand**: hand(k₁) = hand(k₂).

### 2.2 Same-Finger Patterns
- **SFB (Same-Finger Bigram)**: two different keys typed by the same finger in sequence.
- **2u SFB**: SFB with a distance ≥ 2 Ku (e.g. `qa`, `z caps`).
- **SFS / dSFB**: Same-Finger Skipgram (one key intervening).

### 2.3 Rolls
Different fingers on the same hand moving sequentially.
- **Inroll**: outer → inner (pinky → index).
- **Outroll**: inner → outer (index → pinky).

### 2.4 Finger Adjacency
- **Proximal**: adjacent fingers (gap = 1).
- **Medial**: separated by one finger (gap = 2).
- **Distal**: separated by two fingers (gap = 3).

---

## 3. Awkward Motions

### 3.1 Scissors
Geometric column+row change between adjacent fingers.
- **Half Scissor**: 1-row vertical separation.
- **Full Scissor**: 2-row vertical separation (e.g. `wz` with angle mod).

### 3.1a Gap Row-Change
An experimental convenience label for same-hand row-changing motions with a finger gap of 2.

Examples:

- ring ↔ index row changes such as `sr` / `rs`
- pinky ↔ middle row changes of the same physical shape

These are not true scissors, because the fingers are not adjacent. But they can still be notably worse than ordinary rolls, so the scorer may track them separately.

### 3.2 Lateral Stretch Bigrams (LSB)
Same-hand bigrams involving the inner index stretch columns.

### 3.3 SRAF (Same-Row Adjacent-Finger)
Two keys on the same row typed by proximal (adjacent) fingers.

---

## 4. Row-Change Properties

### 4.1 Concordant vs Discordant
The old shorthand "longer finger reaches farther key" is not quite good enough for this repo.

For `rtkey`, concordance should be interpreted through the anatomy in `docs/physical_specs.md`:

- middle and ring are naturally biased upward toward the top row
- index is relatively neutral
- pinky is relatively biased downward toward the bottom row

So for a row-changing bigram:

- **Concordant** means the finger assignment agrees with those natural row biases
- **Discordant** means the assignment fights those natural row biases

Examples on the left hand:

- `ring(top) + pinky(home/bottom)` is more concordant than `pinky(top) + ring(home/bottom)`
- `middle(top) + index(home/bottom)` is more concordant than `index(top) + middle(home/bottom)`

This is still a coarse label, not a full comfort prediction. Direction matters separately, and the same concordance label can feel very different depending on whether the sequence moves upward or downward.

Practical warning:

- concordant does **not** automatically mean easy
- discordant does **not** automatically mean terrible
- especially for outer-finger motions, direction and finger pair often matter more than the concordance label by itself

---

## 5. Overview of Bigram Overlaps

Categories are not mutually exclusive. A single bigram can be an **Outroll**, a **Full Scissor**, and **Discordant** simultaneously.

```
All bigrams
├── Alternation (opposite hands)
└── Same-hand
    ├── SFB (same finger)
    └── Different finger → Roll (In/Out)
        ├── + same row → SRAF
        ├── + row change → (Concordant or Discordant)
        │   └── + adjacent columns → Scissor
        └── + inner column → LSB
```

## 6. Direction Labels

The current implementation uses `reach` and `curl` labels for row-changing bigrams and same-finger motions.

Those labels mean:

- **reach**: the second key is on a higher row than the first key (`row` number goes down)
- **curl**: the second key is on a lower row than the first key (`row` number goes up)

This is an implementation shorthand for the **direction of the transition**, not a complete biomechanical description of every finger in the combo.

That matters most for scissors:

- a scissor usually makes one finger go upward while the other effectively goes downward relative to the hand
- so a scissor is never "pure reach" or "pure curl" in the literal sense
- the label only tells you whether the transition moves **toward the top row** or **toward the bottom row** from the first key to the second

For interpretation, it is usually clearer to read these as:

- `reach` = `upward transition`
- `curl` = `downward transition`

The code still uses `reach` / `curl` today, but docs and analysis should treat them as directional shorthands rather than as full mechanical claims.
