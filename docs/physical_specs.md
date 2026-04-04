A detailed reference for the anatomical constraints, finger lengths, and reach preferences used in this ergonomic model. This model is customized for the user's asymmetrical hand measurements.

## 1. Unit & Geometry Standards

- **Scale**: $1 \text{ Ku} = 1.8 \text{ cm}$.
- **Inward Tilt**: $\approx 21.31^\circ$ (calculated from a $41\text{ cm}$ elbow width and $7.56\text{ cm}$ home-row index width at a $46\text{ cm}$ extension).

## 1. Finger Anatomy

Fingers are unequal in effective length and do not join the palm at the same height. The hand is tilted inward at roughly 30°. All measurements are approximate, in Ku.

**Effective finger lengths** (distal tip to pinky-joint baseline, in cm):

| Finger | Left Hand (LH) | Right Hand (RH) |
|--------|----------------|-----------------|
| Pinky  | 6.5 cm         | 6.8 cm          |
| Ring   | 9.0 cm         | 9.15 cm         |
| Middle | 9.9 cm         | 10.2 cm         |
| Index  | 8.95 cm        | 9.0 cm          |

> [!NOTE]
> Effective length accounts for palm-joint height and true anatomical length. The measurement is the total vertical reach from the pinky base.

**Finger length ordering** (longest → shortest effective reach):

    middle > index > ring > pinky

**Palm-joint height offsets** (how far above the pinky each finger's base sits):

| Finger | Offset above pinky |
|--------|--------------------|
| Pinky  | 0 (reference)      |
| Ring   | +0.6 Ku            |
| Middle | +0.9 Ku            |
| Index  | +0.8 Ku            |

> [!IMPORTANT]
> Effective length (which accounts for palm-joint offset) matters more than true anatomical length for determining reach comfort and scissor awkwardness.

**Finger length ordering** (longest → shortest effective reach):

    middle > index > ring > pinky

## 2. Effective Home Position

When the hands rest on the keyboard with fingers relaxed and straight (not curled), each finger's natural resting point differs from the physical home row due to the inward tilt and unequal effective lengths. **Anchoring the index fingers on F and K (WADF home):**

| Finger | Left Offset (Ku) | Right Offset (Ku) | Natural Position |
|--------|------------------|-------------------|------------------|
| Index  | 0.00             | 0.00              | **Home Row** |
| Middle | **+0.86**        | **+0.99**         | **Top Row** |
| Ring   | **+0.75**        | **+0.81**         | **Top/Top-Home** |
| Pinky  | **−0.18**        | **−0.05**         | **Home Row** |

> [!NOTE]
> Values are in Key Units (Ku). Positive (+) means above index (towards row 0), negative (-) means below.

## 3. Asymmetric Reach Preference

Each finger has an asymmetric reach preference based on its natural rest position:

| Finger | Easier reach      | Harder reach      | Reasoning |
|--------|-------------------|-------------------|-----------|
| Middle | **Extending up** (top row) | Curling down (bottom row) | Longest finger; natural rest is already above home |
| Ring   | **Extending up** (top row) | Curling down (bottom row) | Moderate length; rest position slightly above home |
| Index  | Roughly symmetric  | Roughly symmetric  | Anchored at home; good reach in both directions |
| Pinky  | **Curling down** (bottom row) | Extending up (top row) | Shortest finger + tilt pushes rest point below home |

### SFB Comfort Prediction

For a given finger, a home↔top SFB requires extending, while a home↔bottom SFB requires curling.

- **Middle and Ring**: top-home < home-bottom (extending easier)
- **Index**: ≈ symmetric
- **Pinky**: home-bottom < top-home (curling easier)

These predictions are validated against empirical timing data to refine the ergonomic weightings in the classification engine.
