# HOTPANTS difference imaging: the failing tile and how we call HOTPANTS

Investigation of 2026-11-04 (Fix 23 in `2026_07_12_zeropoint_analysis.md`). Data: Hera Block 35906, 2026-07-12,
`coj2m002-ep07` (MuSCAT4 r′), 86 × 210 s frames, reference `reference_coj_ep07_rp.fits` (10 × 60 s from 2026-07-10).
Files under `/apophis/eng/rocks/Hera/20260712/`.

## Summary

- One of the nine HOTPANTS regions, **region 05 = `[1365:2048, 683:1365]`** (the mid-right tile), has a collapsed
  kernel fit in **68 of 86** frames: kernel sum 0.6–2.1 against 2.8–2.9 in the other eight regions, final stamp
  sigma 3–134 against ≈1.0. Only the worst ~18 frames show up at `examine_subtractions`' 400-count threshold; the
  rest are quietly wrong too. The region holds the brightest star in the field (≈1780, 880 px, saturated with a
  bleed column).
- **Cause: we pass HOTPANTS no mask images.** BANZAI's BPM does flag the saturated pixels, but the e92 we subtract
  is SCI-only, SExtractor's `.bkgsub` check image carries no mask, and `run_hotpants` passes neither `-imi` nor
  `-tmi`. HOTPANTS's fallback `-iu SATURATE` threshold runs on the background-subtracted image (where SExtractor's
  inflated background under the star drops ~40 % of the plateau below threshold) and, more importantly, its
  substamp search only looks for bad pixels *inside its own stamp cell*: a saturated star 4 px outside a cell seeds
  a "substamp" on its 36 000-count wings, and that one substamp wrecks the region's fit.
- **Fix (code, 2026-11-04):** `create_hotpants_mask()` (`photometrics/image_subs.py`) masks `e92 ≥ SATURATE` plus
  any BPM pixels, grown by the substamp half-width (`-rss`, ≈32 px), and `determine_hotpants_options()` passes it
  as `-imi`. Region 05 is repaired on every frame tested; the other regions are unchanged to <0.01 mag at Didymos.
- **The two frames the saturation mask does not repair (0086, 0090)** carry bright streaks — stars smeared across
  the frame by a telescope tracking jump during the exposure (Tim), satellite trails not excluded — that stay
  *below* saturation, land inside a substamp and dominate the region's joint kernel fit (§4a). A "science-only"
  term (bright in the science image where the template holds no source) added to the mask repairs both, makes no
  frame worse night-wide and cannot blank a target (`-imi` only removes pixels from the kernel fit). Implemented
  as part of Fix 23 (second commit).
- **ZUDS:** no upstream changes since the commit the local checkout is on (16a8f03, 2020-08-06). Our call is a
  faithful copy of `zuds/hotpants.py` except for the parts that needed ZUDS's own infrastructure (the mask, the
  weight-map noise images) and two option choices (`-ko 4 -bgo 0`); the missing mask is the one that matters.
- **2026-07-19/20 follow-up (§7):** the seeing-scaled kernel and substamp sizes fail outright on a poor-seeing
  night (Didymos's tile on all 72 r′ frames of 07-19) and are replaced by fixed `-r 10 -rss 25`. The number of
  kernel stars a region builds decides whether its fit survives, and that depends on the field and template, so no
  single `-ft` is right: HOTPANTS's own per-region fallback (`-ft 10 -nft 0.264 -sft 0.5`) is used instead.

## 1. Symptom

`examine_subtractions` (`core/views.py`) splits each e93 into a 3 × 3 grid and takes the mean/std of a 21 × 21 px box
at each tile centre. On the 86 r′ frames (table `subtraction_analysis/examined_subtractions_table_2026-07-12.ecsv`):

| tile | median box mean | min | frames with \|mean\| > 400 |
|---|---|---|---|
| mid-right (HOTPANTS region 05) | **−96.6** | −555.8 | **17** |
| mid-left / mid-mid / low-mid | −2.3 / 1.9 / −0.2 | −1014 / −2880 / −2259 | 1 each (0090, 0090, 0086) |
| the other five | ≈0 | > −8 | 0 |

The e93 headers carry HOTPANTS's own per-region diagnostics (`-hki`): `KSUMnn` (kernel sum = image/template flux
ratio), `FSIGnn` (final stamp figure of merit), `X2NRMnn` (mean (diff/noise)²). Census over all 86 production e93s,
flagging a region when `FSIG > 3` or its `KSUM` differs from the frame's median by > 0.3:

- region 05 bad in **68 / 86** frames (`KSUM05` 0.60–2.14, `FSIG05` 3.2–134); median `FSIG05` 12.5 against 1.05–1.11
  elsewhere;
- region 01 bad in 0086 (`KSUM` 0.25, `FSIG` 300), regions 03/04/05 bad in 0090 (the frame with the cloud/gradient,
  `L1SIGMA` 97) — not a seeing effect: both frames carry bright sub-saturation streaks (§4a);
- `KSUM` ≈ 2.8–2.9 is *expected*: the template is ten 60 s frames scaled to ZP 25 (`normalize()`), i.e. a 60 s
  equivalent image, against 210 s science frames: 210/60 ÷ 10^(0.4 (25 − 24.8)) = 2.9. Not a bug.

Didymos sat in region 04 (the centre tile; x 699–1328, y 1071–1137) all night, so region 05's failure mostly
contaminates the tile statistics and the background of the centre-right border, not the target aperture directly;
the frames that do hurt the lightcurve are the ones where the centre region failed too (0090; 0086's region 01).

## 2. Mechanism

Re-running the production command line on frame 0063 with `-v 2` (production discards HOTPANTS's output) and
reading `hotpants` 5.1.11 (`~/git/zuds-pipeline/hotpants/`, the fork ZUDS vendors) gives the chain:

1. **The flags exist but never reach HOTPANTS.** The archive e91 BPM has bit 2 on 3815 pixels, exactly the
   `e92 ≥ SATURATE` set (3803). `run_pipeline` writes the e92 as a single SCI HDU, SExtractor's `-BACKGROUND`
   check image (`-inim`) has no mask, and `determine_hotpants_options()` (`photometrics/external_codes.py`) builds
   the command without `-imi`/`-tmi`. The BPM is only ever used for the reference *weight* map
   (`create_weight_image`).
2. **`-iu SATURATE` under-flags.** It is applied to the `.bkgsub` image. SExtractor's BACK_SIZE 64 background mesh
   balloons under the bright star (1393 counts vs 858 sky), so ≈40 % of the 119–122 k plateau falls below 117 760
   after subtraction: 2225 of 3803 saturated pixels are flagged.
3. **Flagged pixels do not protect stamp selection.** In `functions.c` `getPsfCenters()` / `checkPsfCenter()` scan
   for the brightest peak in each 85 × 85 px stamp cell and reject a candidate only if a bad pixel (`bbit = 0xbf`)
   lies in the part of its 65 × 65 substamp box *inside the cell* (`if (k >= xLen) continue`). `makeInputMask()`
   grows the bad pixels by the kernel half-width, but `spreadMask()` writes only `FLAG_OK_CONV` (0x40), the one bit
   `bbit` excludes, so the spread never affects stamp selection. On 0063 the star core is at (1781, 924); the stamp
   cell `xs=405, ys=297` (region coords) ends at x = 1769; its brightest pixel is the star's spike ramp at
   (1769, 895) — 36 000 counts, the top-ranked substamp of the region — and the fit on that truncated star gives
   `KSUM05 = 1.25`, `FSIG05 = 90`.

So an *external* mask has to carry the geometry HOTPANTS does not: every pixel within a substamp half-width of
saturation must be ineligible as a substamp centre. Growing the saturation mask by 3 px happened to work on 0063
(one masked pixel crossed the cell edge) but fails on 0090/0120/0130 at half the substamp width; the full `-rss`
growth works on all.

## 3. Experiments (frame 0063 unless stated; re-runs into scratch, inputs read-only)

Scored by per-region `KSUM`/`FSIG`, the 3 × 3 tile means, and a 6 px aperture at Didymos' catalogued position.

| variant | region 05 (`KSUM`, `FSIG`, tile mean) | other frames / notes |
|---|---|---|
| A production command line | 1.25, 90.1, −411 | reproduces the e93 on disk exactly |
| B1 `-imi` science mask (≥ 0.9 SATURATE on `.bkgsub`, grown 3 px) | 2.86, 1.08, −6 | 0086 region 01 and 0090 regions 04/05 still bad |
| B6 same mask, no growth; B7 `-iu 0.9·SATURATE` | 1.25, 90 | growth is what matters, not the threshold |
| P1 `-imi` = (`e92 ≥ SATURATE` ∪ `.bkgsub ≥ 0.9 SATURATE`) grown by `rss` (32 px) | 2.87, 1.07, −5 | fixes region 05 on 0063/0086/0090/0120/0130; half-`rss` growth fails 0090/0120/0130 |
| B2–B5 template masks (zero coverage, zero pixels, bright cores, bad rms) | 1.25, 90 | no effect |
| C/M fixed noise maps (finite `BIG_RMS` instead of ∞ → resampled garbage; masked saturation) | as B | no measurable effect |
| G `-ft 10` (substamp peak threshold 10σ instead of 20σ) | — | also repairs 0086 region 01 and 0090 regions 03/04; ≤ 0.01 mag at Didymos on good frames |
| D `-bgo 0` (constant background, both inputs are background-subtracted) | — | also repairs 0090 region 04 (and 0086 region 01 with P1) |
| E `-ko 4 -bgo 0` (ZUDS's choice) | all nine regions destroyed | ≈12 substamps per region cannot support a 4th-order spatial kernel |
| K `-c i` (convolve the image) | — | halves the e93 noise (MAD 22 vs 35) but convolves Didymos: +0.02 … +0.17 mag in a 6 px aperture → not usable with small apertures |
| J `-nsx/-nsy 10` | — | same as G |

Substamp starvation is general: with the default `-ft 20` (peak ≥ 20 σ of the *template* sky noise, i.e. roughly
r′ ≲ 14.6 here) the 2048² frame yields ≈110 substamps, 20 of 36 stamp cells in region 05 find none, and the kernel
(3 Gaussians × orders 6/4/2 = 49 basis functions × `-ko 2` = 294 unknowns per region) is fitted from ~12 stars.

## 4. Night-wide impact on Didymos (all 86 r′ frames)

All 86 r′ frames re-subtracted in scratch with the production command line plus (P1) the `rss`-grown science mask
and (P2) the mask plus `-ft 10`; same noise images as production. Didymos measured with a 6 px aperture and a
15–25 px sky annulus at the positions in `aper_photometry_35906_rL1ZPAPER.ecsv`; p2p = 1.4826·MAD of consecutive
differences / √2, as in Fix 22.

| | production | P1 mask | P2 mask + `-ft 10` |
|---|---|---|---|
| frames with a failed region | 68 (region 05 in 67) | **2** (0086 region 01, 0090 regions 03/04 — the streaked frames, §4a) | 3 (region 05 on 0105/0106/0108, FWHM 1.10″, `KSUM` 2.0–2.5 but `FSIG` ≈1.3) |
| median `FSIG05` | 12.5 | 1.13 | 1.10 |
| Didymos: p2p scatter | 0.0377 | 0.0377 | 0.0367 |
| Didymos: MAD about a 7-point running median | 0.050 | 0.050 | 0.056 |
| frames changed by > 0.02 mag | — | **0 of 86** (identical) | 6 (0065/0066/0069/0127 ±0.02–0.03, 0090 +0.10, 0129 −0.08) |

HOTPANTS fits each region independently and Didymos never left region 04, so the mask repairs the mid-right tile
without touching a single Didymos measurement: the r′ curve's scatter is set by photon/sky noise and the
unflagged-region residuals, not by the failed tile. `-ft 10` does perturb the centre-region kernel (six frames move,
two by ≈0.1 mag, and the running-median scatter gets slightly worse) for no net gain, so it is not adopted. The two
remaining failures (0086, 0090) are not a seeing effect — see §4a; 0090 is the cloud-affected frame already excluded
from the lightcurve.

### 4a. The two residual failures: sub-saturation streaks (0086, 0090)

Looked at on 2026-11-04 after the commit, prompted by Tim's look at 0086 (`/data/tlister/hotpants_demo/`:
`side_by_side.py <frame>`, `trail_exp.py <frame>`, figures `out/*_region01.png`, `out/*_fullframe.png`).

- **0086, region 01 (`[683:1365, 1:683]`)**: the aligned template has no coverage in the bottom 123 rows (the
  pointing offset is larger than 0063's 64 rows) and a broad bright arc, 80–98 k counts and *below* the 117 760
  saturation level, runs across the bottom of the science frame — a bright star smeared by a telescope jump during
  the exposure (every bright star in 0086 has a matching streak; Tim), not a satellite. 22 of the 36 stamp cells find no usable substamp;
  of the 14 that do, the one centred at (1091, 142) has 954 pixels of 5 000–84 500-count science-only flux inside its
  61 px box (template there: 162 counts). HOTPANTS vetoes a substamp only for masked or over-limit pixels, so the
  stamp is accepted, the region's first joint least-squares solution is dominated by it (all 14 stamp sigmas 100–5 300
  against ≈1 in a healthy region), and the relative clip (`mean + 2σ`) rejects nothing → `KSUM` 0.25, `FSIG` 300.
- **0090**: a wide, partly saturated streak (same origin, or a satellite) crosses regions 03, 04 (Didymos's tile)
  and 05, plus thinner ones. The saturation mask covers only the saturated part of the trail (x < 350), which is why it repaired region
  05 but not 03/04 (`FSIG` 62 → 1.2, but 57 → 62 and 847 → 847).
- **Experiment T** — add to the committed mask the science-only bright structure,
  `(sci > 4·template + 1000) ∧ (sci > 5000)` grown by `rss`: 0086 → all nine regions `FSIG` ≤ 1.42; 0090 → regions
  03/04/05 `FSIG` 1.02/1.12/1.21 and `KSUM` 2.7, but region 02 (where the trail's bright end lies) goes 1.17 → 6.9
  with 19.5 % of the region masked and only 8 substamps — the criterion needs tuning before it could be adopted.
- `-imi` does **not** blank output pixels: the 1e-30 fill count is the same in the production, committed-mask and
  experiment e93s (0086: 114 679 / 114 753 / 114 755), so a science-only mask would only keep a transient out of
  the kernel stamps (which is what one wants) — it would not erase a bright target from the e93.
- Night census: only 0086 and 0090 have > 3 300 science-only bright pixels (the other 84 frames sit at 2 750–3 950,
  the bleed column of the region-05 star); Didymos peaks at ≈430 counts above background in these frames, far below
  the 5 000-count criterion.
- **Night-wide (all 86 frames, `night/run_night_trail*.py` → `night_trail*_results.json`)**, C = committed mask,
  T = C ∪ `(sci > 4·template + 1000) ∧ (sci > 5000)`, T2 = C ∪ `(sci > 5000) ∧ (template < 100)` (template sky
  0.3 ± 7.6 counts, i.e. "bright in the science image where the template holds no source"), both grown by `rss`:

| | C (committed) | T | T2 |
|---|---|---|---|
| frames with a failed region (`FSIG` > 3) | 2 (0086 r01, 0090 r03/r04) | 5 (0104/0105/0106/0108/0112, regions 06/08, `FSIG` up to 20) | **0** |
| regions worse than C by > 0.3 in `FSIG` | — | 9 (the five sharp frames + 0090 r02) | 1 (0090 r02: 1.17 → 2.09) |
| regions better than C by > 0.3 | — | 0086 r01, 0090 r03/r04 (+ 9 marginal ones) | 0086 r01 (300 → 1.4), 0090 r03 (62 → 1.0), r04 (847 → 1.1) |
| max \|ΔKSUM\| vs C on the other 84 frames | — | 0.32 | 0.03 |
| mask fraction, median / max | 0.6 % / 8 % | 4.3 % / 13.9 % | 3.2 % / 8.0 % |
| Didymos points changed > 0.02 mag vs C | — | 0090 only (+0.095) | 0090 only (+0.095) |
| Didymos p2p / running-median MAD | 0.0377 / 0.0501 | 0.0345 / 0.0477 | 0.0354 / 0.0474 |

  T fails because on the sharpest frames (1.10″ against the 1.44″ template) a bright star's *core* exceeds 4× the
  broader template core and gets masked. T2 cannot touch a star (any pixel with > 5 000 science counts has a
  template counterpart of ≳ 1 700 counts) and only flags science-only structure: trails, ghosts and the bleed column.
  Its one side effect, 0090 region 02 at `FSIG` 2.1, is within the tolerance of the other regions. The single
  Didymos change is 0090, whose tile was broken before and is now fitted — the frame is excluded from the
  lightcurve anyway. **T2 is implemented** (`create_hotpants_mask(..., bkgsub_file, template_file, sci_min,
  template_max)`, called from `determine_hotpants_options()` with `sci_min = scibkg + 140·σ_sci` and
  `template_max = refbkg + 13·σ_ref`, i.e. ≈5 200 and ≈100 counts on this night); the mask header records
  `MASKSCI`/`MASKTMPL`/`MASKNSCI`.

## 5. ZUDS and HOTPANTS upstream

- `zuds-survey/zuds-pipeline`: last commit `16a8f03` (2020-08-06) = the local `~/git/zuds-pipeline` checkout
  (local diff is two debug prints). No updates.
- `zuds-survey/hotpants`: fork of `acbecker/hotpants` 5.1.11; adds only a macOS `Makefile` check (`1d7065f`,
  2018). `acbecker/hotpants` master (2017) adds two compile fixes in `extractkern.c` over LCO's `6d85a93` SRPM
  (2013); nothing that changes results. Both the workstation and apophis2 binaries report 5.1.11.
- What `zuds/hotpants.py` does that `determine_hotpants_options()` does not:

| ZUDS | NEOexchange | effect here |
|---|---|---|
| `-imi submask` = science mask ∪ aligned reference mask (incl. SWarp zero-weight) | nothing | **the failure** |
| noise = 1/√weight with `BIG_RMS` at masked and ≥ 0.9·SATURATE pixels | science: SExtractor `BACKGROUND_RMS`; template: 1/√weight incl. ∞, then LANCZOS3-resampled (375 k zeros, 4.5 k negatives) | not measurable on the fits; worth cleaning up |
| `-ko 4 -bgo 0` | defaults `-ko 2 -bgo 1` | `-ko 4` catastrophic here; `-bgo 0` mildly helpful |
| `+150` count pedestal on the bkgsub image | none | none |
| `satlev = 5e3` (ZTF units) | `MAXLIN`/`SATURATE` from the header, for both `-tu` and `-iu` | template `-tu` is in the wrong units (template ≈ sci/2.9) but changing it does nothing |

Also noticed, not acted on: the aligned template has a 64-row / ~10-column zero strip (pointing offset between the
07-10 reference and 07-12 science frames) that HOTPANTS treats as valid data, so the e93 shows the raw science image
there and `X2NRM` is huge in regions 00/01/06; harmless for a centre-field target.

## 6. What changed and what is left

**Done (Fix 23):** `create_hotpants_mask(fits_file, dest_dir, halfwidth, ...)` in `photometrics/image_subs.py`:
saturation ∪ BPM ∪ science-only structure (§4a, T2), grown by `-rss`; `determine_hotpants_options()` calls it and
adds `-imi <e92>.mask.fits`. Tests: `TestCreateHotpantsMask` (`test_image_subs.py`, 12 tests), updated
`TestDetermineHotpantsOptions`/`TestHotpantsRunner` expectations (self-subtraction regression pixels moved by
< 4 counts; the science-only term is inert on a self-subtraction).

**Candidates, not adopted without a decision:**
- `-ft 10` (or `-nsx/-nsy 10`): more substamps; repaired 0086/0090 in the five-frame tests but over the whole
  night it moves six Didymos points (two by ≈0.1 mag), leaves region 05 marginal on the three sharpest frames and
  does not reduce the scatter (§4). Not recommended as is. *Superseded by §7: with fixed `-r 10 -rss 25` the
  threshold no longer moves the 07-12 photometry, and `-ft 10` with a per-region fallback is now the setting.*
- `-bgo 0`: both inputs are background-subtracted; a constant per region is the physically right model. Repaired
  0090's centre region in the five-frame test; not run night-wide.
- Let HOTPANTS choose the convolution direction (drop `-c t`), or convolve the image only when the science FWHM is
  below the template's: the three `-ft 10` marginals (0105/0106/0108) are the sharpest frames of the night (1.10″
  against the 1.44″ template). Needs the photometry side to understand a convolved target (§3, variant K).
- Finite noise maps: write `BIG_RMS` instead of ∞ in `create_rms_image` before SWarp resamples the template rms;
  add `BIG_RMS` at saturation in the science rms.
- Mask the template's zero-coverage strip (`-tmi` from the aligned weight map) and make
  `examine_subtractions`' default threshold ≈400 with a signed (negative-mean) criterion.
- Re-running the DIA on 35906/36005 would change the e93 tiles and the `examine_subtractions` flags but not one
  Didymos measurement (§4), so the Fix 9/Fix 22 photometry stands; regenerate only if the e93 files themselves are
  a deliverable.

## 7. 2026-07-19/20: kernel size and the kernel-star threshold

Work of 2026-11-15 to 2026-11-25 on Blocks 36071 (2026-07-19, Field #13, 72 × 270 s frames per camera) and 36104
(2026-07-20, Field #14, 55 per camera), files under `/apophis/eng/rocks/Hera/2026071{9,20}_refit/`. Both nights are
far poorer than 07-12: r′ FWHM 1.9–5.4″ on 07-19 against a 2.3″ template. Didymos is in region 04 on every frame of
both nights. Scratch scripts and results: `/data/tlister/hotpants_demo/0719_test/` (`scripts/`, `night_ep07/`,
`ftstudy/`).

### 7.1 Fixed kernel and substamp sizes

`determine_hotpants_options()` used to scale both sizes with the science seeing (`-r 2.5·FWHM`, `-rss 6·FWHM`, in
pixels). On 07-19 that gives `-r` 18–50 px and `-rss` 43–121 px, against stamp cells of ≈114 px. The substamps no
longer fit, and HOTPANTS responds by cutting the number of cells ("too many stamps requested"): from 6 × 6 per
region to 5 × 5 at 1.9″ (frame 0080) and to 2 × 2 at 4.8″ (frame 0143), where no region builds more than
two stamps. All 72 r′ frames were re-subtracted four ways
(`scripts/night_ep07.py` → `night_ep07/results.json`, tallied by `ftstudy/tally_rss.py`); a region counts as failed
when `FSIG > 3` or its clipped residual sigma exceeds 200 counts:

| variant | frames with a failed region | Didymos tile failed | failed regions (of 648) |
|---|---|---|---|
| seeing-scaled `-r`/`-rss`, default `-ft 20` (as committed) | **72** | **72** | 496 (all nine on 29 frames) |
| A: `-r 10 -rss 25 -ft 10` | **3** | 3 (0143, 0144, 0147; FWHM 4.7–5.2″) | 3 |
| B: `-r` = 1.15 × kernel FWHM (min 10), `-rss 2.5·r`, `-ft 10` | 15 | 12 | 30 |
| C: as B with `-ft 5` | 6 | 4 | 6 |

The kernel FWHM in B and C is the quadrature difference of the science and template FWHM, i.e. the size the kernel
physically has to carry; it only departs from 10 px above ≈3.3″ seeing and is worse than the fixed size wherever
it does. Below 3.5″ (53 frames) A, B and C have no failed region at all. Fixed sizes also help the good night:
re-running 07-12 with `-r 10 -rss 25` at `-ft 20` leaves no failed region in any of the four bands, where the
production run with seeing-scaled sizes had 24 g′ frames failing region 05 (that rerun reused the masks grown with
the old `rss`). **`-r 10 -rss 25` is adopted**; the mask is grown by the same `rss`.

### 7.2 The number of kernel stars decides, not the filter

The apophis2 e93s of both nights were made with `-r 10 -rss 25 -ft 10`. At that setting the 07-19 g′ Didymos tile
was garbage on about 70 of 72 frames, and g′ was re-run at `-ft 5`. That looks like a g′ problem and is not: g′ on
07-20, a different field and template, has no failed region at `-ft 10`.

With `-c t` HOTPANTS takes its kernel stars from the *template* only (`getPsfCenters()`: peaks above
`ft` × the template stamp noise), at most one per stamp cell, and there are `int(nsx) × int(nsy)` = 6 × 6 = 36
cells in each of the nine regions. The 07-19 g′ target tile builds a median of 3 stamps at `-ft 20`, 6 at `-ft 10`
and 10 at `-ft 5`. Over all three nights, four bands and three thresholds (852 frames, 23 004 region fits;
`ftstudy/night_ft.py` → `ft_07{12,19,20}.jsonl`, each frame re-run from its own `DIFFCMD` with `-ft 20/10/5 -nft 0
-v 1`) the stamp count predicts failure cleanly:

| stamps built in the region | regions failed |
|---|---|
| ≤ 5 | 498 / 498 (100 %) |
| 6 | 255 / 486 (52 %) |
| 7 | 62 / 610 (10 %) |
| 8–9 | 87 / 1494 (6 %) |
| 10–12 | 30 / 3007 (1 %) |
| ≥ 13 | 168 / 16 909 (1 %) |

The `-ko 2` spatial variation costs six coefficients per kernel component, so a region needs comfortably more than
six stars. "Failed" here is stricter than in §7.1: `FSIG ≥ 3`, or `KSUM` more than 15 % from the frame's median, or a
clipped residual sigma more than 3× the best that region reached at any threshold. The third test is needed because
**the header `FSIG` does not reveal a starved fit**: 26 g′ target tiles on 07-19 at `-ft 10` (all with 6 stamps) have
`FSIG` ≈ 1.5 with a residual sigma of ≈21 000 counts against 33, and Didymos 1.7 mag off.

### 7.3 Fixed thresholds against a per-region fallback

Regions are fitted independently, so any rule of the form "use threshold a, or b where fewer than N stamps were
built" can be scored from the fixed-threshold runs (`ftstudy/final_ft.py`). Frames with any failed region / with the
Didymos tile failed, per night (344, 288 and 220 frames) and in total:

| rule | 07-12 | 07-19 | 07-20 | all 852 | failed regions (of 7668) |
|---|---|---|---|---|---|
| fixed 20 (HOTPANTS default) | 0 / 0 | 191 / 176 | 95 / 1 | 286 / 177 | 769 |
| fixed 10 | 2 / 0 | 88 / 78 | 3 / 1 | 93 / 79 | 186 |
| fixed 5 | 73 / 0 | 17 / 4 | 3 / 1 | 93 / 5 | 145 |
| 20, dropping to 10 if < 10 stamps | 0 / 0 | 89 / 78 | 7 / 1 | 96 / 79 | 190 |
| 20, dropping to 5 if < 10 | 0 / 0 | 19 / 4 | 8 / 1 | 27 / 5 | 49 |
| 10, dropping to 5 if < 8 | 2 / 0 | 54 / 11 | 2 / 1 | 58 / 12 | 82 |
| 10, dropping to 5 if < 9 | 2 / 0 | 32 / 11 | 2 / 1 | 36 / 12 | 60 |
| **10, dropping to 5 if < 10** | 2 / 0 | 22 / 8 | 3 / 1 | **27 / 9** | 53 |
| 10, dropping to 5 if < 11 | 2 / 0 | 17 / 4 | 3 / 1 | 22 / 5 | 48 |
| 10, dropping to 5 if < 12 | 2 / 0 | 17 / 3 | 3 / 1 | 22 / 4 | 47 |
| 20 → 10 → 5 ladder at < 10 | 0 / 0 | 23 / 8 | 7 / 1 | 30 / 9 | 57 |

- **A low threshold everywhere is not safe.** Fixed 5 moves its failures to the good night: 73 frames on 07-12
  with the kernel sum more than 15 % off in an outer region (regions 00, 03, 05, 06; never the target tile). On
  07-19 g′ frame 0100 the kernel sum varies by up to 22 % between regions at `-ft 5` against ≈3 % at `-ft 10`.
- **Trigger level.** `< 10` is adopted. `< 11` rescues four more Didymos tiles, all on 07-19 (bad-seeing r′ and i′
  frames), but moves 69 of the 72 r′ target tiles on that night to `-ft 5` instead of 16, where the r′
  point-to-point scatter was 0.066 against 0.060 mag (0.059 against 0.045 below 3″ seeing). The estimator is good
  to about ±0.01–0.015 at this sample size, so this is a judgement, not a measurement.
- **The threshold does not bias the photometry** where the tile is healthy: the Didymos 6 px magnitude differs
  between thresholds by ≤ 0.002 mag in the median (07-20 g′ at 10 − 20: −0.008), with a frame-to-frame sd of
  0.003–0.005 mag on 07-12 (z_s 0.008) and 0.006–0.024 on the two poor nights. r′ point-to-point scatter at
  `-ft 20`/`10`/`5`: 0.033/0.034/0.035 (07-12), 0.060/0.060/0.066 (07-19, 53/67/72 usable frames),
  0.079/0.074/0.070 (07-20). §4's objection to `-ft 10` (six 07-12 Didymos points moved, two by ≈0.1 mag) was made
  with the seeing-scaled sizes and does not survive `-r 10 -rss 25`.
- **What is left is not a star-count problem:** frames with seeing above ≈4.6″, and about a dozen g′ frames on
  07-19 with a non-target region that fails even at `-ft 5`.

### 7.4 The HOTPANTS fallback (`-nft`, `-sft`)

HOTPANTS already has this rule (`main.c`, after the stamp search for each region): if the fraction of stamp cells
that built a stamp is below `-nft`, the region's threshold is multiplied by `-sft` and the search is repeated,
once, for that region only. The defaults (`-nft 0.1`, `-sft 0.5`) fire below 4 of 36 stamps, too late to be of use
here. `determine_hotpants_options()` now passes

    -ft 10 -nft 0.264 -sft 0.5

with `nft = (min_stamps − 0.5) / (int(nsx) · int(nsy))` and `min_stamps = 10`, rounded to three places and capped
at 1 (HOTPANTS truncates `-nsx`/`-nsy` to integers and aborts on `-nft` > 1). Checked with `ftstudy/probe.py` and
`check3.py`:

- 07-19 g′ 0100 with `-ft 10 -nft 0.25 -sft 0.5`: regions 02–05 (8, 8, 6 and 8 stamps) are rescaled and reproduce
  the fixed `-ft 5` `KSUM`/`FSIG` exactly; the other five regions are unchanged.
- 07-20 r′ 0070 with `-nft 0.264`: nothing is rescaled and all nine regions are pixel-identical to the production
  e93.
- 07-20 g′ 0070: regions 01, 07 and 08 are rescaled; every other region is pixel-identical to production apart
  from the single border row/column shared with a rescaled neighbour.
- A plain local `-ft 10` re-run reproduces the production e93 with no differing pixel, so the comparisons are
  against a faithful baseline.

Tests: the expected command lines in `TestDetermineHotpantsOptions`/`TestHotpantsRunner` gain
`-ft 10 -nft 0.264 -sft 0.5` and `-r 10.0 -rss 25.0`; the self-subtraction regression pixels are unchanged by the
fallback.

### 7.5 Consequences and limits

- **No re-run of delivered photometry is needed.** Under the adopted rule the Didymos tile is unchanged on 07-20 in
  all four bands and on 07-19 g′ (all 72 tiles go to `-ft 5`, as delivered); 16 of the 72 r′ tiles on 07-19 would
  be refitted at `-ft 5`.
- One retry step only: a 20 → 10 → 5 ladder would need a HOTPANTS patch and scores no better (table above).
- `run_hotpants()` discards HOTPANTS's output, so the stamp counts and any rescaling are not recorded; the header
  `FSIG` is not a substitute (§7.2). A region health check would need the per-region residual sigma.
- The evidence is three nights, two fields and one instrument (2048² MuSCAT4 frames, 36 cells per region). The
  10-stamp level is untested on other cameras; on a frame small enough that a region holds fewer than 10 cells the
  cap makes the fallback fire whenever any cell is empty.
- An earlier proposal to splice individually re-run regions into the production e93 (2026-11-04) was set aside as
  too invasive; the fallback does the same job inside a single HOTPANTS run.
