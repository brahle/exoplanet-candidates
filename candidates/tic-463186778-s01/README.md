# TIC 463186778 / S01

## Source attribution: neighbouring eclipsing binary

Reviewed 2026-12-09T11:42:16Z. The dips are located on the published eclipsing binary TIC 463186858 (Kostov et al. 2025, TESS Ten Thousand table 3, Tmag 14.18, P 3.636975 d, primary depth 50 ppt), about 74 arcsec from this aperture target, not on the target.

Difference-image centroids (LEO-vetter PRF fits, from the co-aperture signal tic-463186783-s01, which shares these events):

| Sector | Camera/CCD | Centroid to EB (px) | Centroid to targets (px) | Implied EB depth, lower bound |
|---|---|---|---|---|
| 10 | 3/2 | 0.14 | 3.62 | 0.16 |
| 37 | 3/2 | 0.08 | 3.63 | 0.15 |
| 63 | 3/1 | 0.06 | 3.63 | 0.15 |

No fainter star near the centroid can supply the flux deficit, and the target positions show no significant deficit. Period differs from the published binary by 9.3e-06 (fractional); the epoch agrees within 0.005 transit durations, and all 29 saved event centres fall within 0.13 durations of the published ephemeris (no published ephemeris errors, so not uncertainty-qualified).

Assessment: **false positive, eclipse on another star.** Measurements and first public disclosure are unchanged. Version 0.2.3 is archived unchanged in [evidence/prior-v0.2.3](evidence/prior-v0.2.3/README.md); the [review record](evidence/source-attribution.json) keeps its assessment and novelty. Amendment ledger: batch `source-attribution-2026-12-09`.

The remaining text is from version 0.2.3: its measurements stand, its classification is superseded above.

## Diagnostic figures

![Five-panel diagnostic](evidence/figures/diagnostic.png)

Saved signed local profiles; all numeric events, including negative depths. Failures and excluded clock products remain in the context. Display-bin error bars are uncalibrated white standard errors.

All event pages: [events-01.png](evidence/figures/events-01.png), [events-02.png](evidence/figures/events-02.png).

[Plot context](evidence/figures/plot-context.json) · [Saved plot vectors](evidence/figures/plot-data.npz) · [Rendering methods](../../docs/diagnostic-figures.md).


**Provisional unclassified transit-like signal.** Source attribution and timing consistency are unresolved.
Binary, blend and instrumental explanations remain open. This is a dated evidence record, not a verified planet.

Diagnostic period: 3.6369411780 ± 1.52e-05 d.
Epoch: BJD_TDB 2458546.28065451 ± 0.00525 d.
Duration: 3.5733 h (± 0.172 h; conditional diagnostic error).
Linear-baseline depth: 1046.3 ± 51.0 ppm,
from 29 usable events in 5 sectors.
Errors are conditional diagnostic estimates.

Both saved baseline orders give positive aggregate dips. The minimum conditional depth/error
over sector leaveouts is 16.9; it is not a false-alarm probability.
Odd/even depth contrast: 2.21 conditional error units. The saved odd/even diagnostic supplies no definitive classification.
The [photometry](evidence/photometry.json) retains unusable events, alternate reductions,
phase controls and timestamp-withheld products. [Robustness](evidence/robustness.json),
[timing](evidence/timing-summary.json) and [alternative signals](evidence/alternative-summary.json)
retain adverse evidence, signed secondary/odd-even/harmonic probes and failures. Strong
secondary or odd/even differences can favour a binary explanation; those probes have not
been calibrated into a definitive classification.

The immutable discovery seed and adopted diagnostic hypothesis are in [settings](analysis-settings.json).
The aperture TIC is not an established physical host; any Gaia DR3 catalogue association
is separate from attribution of the dip.
Read [novelty limits](NOVELTY.md) and [reproduction coverage](REPRODUCIBILITY.md).

## Catalogue stellar context

The [pinned TIC/Gaia context](evidence/stellar-catalogue.json) supplies aperture-star Teff, radius, mass, TESS magnitude and distance with catalogue uncertainties. The structured host block marks the physical host and dilution unresolved; these are catalogue values, not a planet-radius inference. Gaia association: associated.

## Progressive Phase 4 follow-up

Fresh checks use 7 timing-qualified primary sectors, with one reduction per sector. Diagnostic warning flags: scanned_secondary_uncorrected. [Detailed results and missing checks](evidence/vetting-findings.json). These descriptive flags do not assign a planet probability. The initial screen remains incomplete and source attribution unresolved.
