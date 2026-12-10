# Dated source review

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

## Earlier dated checks (superseded current status)

# Dated catalogue check

MCP checked 2026-10-14T22:20:56.261093+00:00 at the adopted diagnostic period, using the recorded
120-arcsecond cone and period/harmonic matching arguments. The [receipt](evidence/catalogue-check.json)
lists checked snapshots, source timestamps and declared unindexed sources. No matching record was returned in those indexed checks.

[Additional saved hypotheses](evidence/direct-catalogue-hypotheses.json) retain any direct-source
matches supplied to this export. An empty list does not attest that a direct catalogue query
succeeded or was performed. The batch catalogue-snapshots.json lists direct-screen coverage;
an empty snapshot list means no direct-screen receipt was supplied.

Literature completeness, catalogue gaps, proper-motion/epoch reconciliation,
physical-host attribution and discovery priority remain unresolved.
