# Source attribution review, 2026-12-09

[tic-463186778-s01](../candidates/tic-463186778-s01/README.md) moves from version 0.2.3
to 0.3.0. Its 3.637-day dips are located on the published eclipsing binary
TIC 463186858 (Kostov et al. 2025, ApJS 279, 50, TESS Ten Thousand table 3,
[doi:10.3847/1538-4365/ade2d8](https://doi.org/10.3847/1538-4365/ade2d8)), about
74 arcsec away, not on the aperture target.

Basis: difference-image centroids in TESS sectors 10, 37 and 63 lie 0.06 to 0.14
pixels from the binary and 3.6 pixels from the target; no other catalogue star near
the centroid can supply the flux deficit; the target position shows no significant
deficit; the period and all 29 saved event centres match the published ephemeris.
The record is `evidence/source-attribution.json`, sealed with the dossier.

The assessment is now `false_positive` (eclipse on another star), source localisation
`contradicted` and novelty `previously_reported`. Version 0.2.3 is archived unchanged under
`evidence/prior-v0.2.3`, and the review record keeps the previous assessment and novelty.
Measurements, earlier history and the first public disclosure (2026-10-14) are unchanged.
The phase4-scaled-b003 ledger and its v0.1.0 release are unchanged; the new review and
ledger are in [batches/source-attribution-2026-12-09](../batches/source-attribution-2026-12-09/README.md).
Until a release contains version 0.3.0, the dossier is `disclosed` with no release URL.

`scripts/record_source_attribution.py` stages such an amendment from a sealed
`vet-eb-pixel-attribution` run (see [batch publication](batch-publication.md#source-attribution-amendments)).
It refuses unverified or changed review bytes, a dossier that changed since the review,
unlocated signals, private paths and released batch ledgers; an identical repeat changes
nothing. It never pushes or releases.
