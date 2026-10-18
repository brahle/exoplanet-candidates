# Phase 4 b007 and b008: final diagnostic evidence

This release adds **18 unclassified dossiers and 72 images**, with a complete
ledger for **300 registered signals**. Earlier 445 dossiers remain unchanged.
This batch used the final LEO1.2.0 default recipe followed by input repairs,
rather than the earlier reusable-verifier dossier selection rule.

| Batch | Registered | Complete pass / dossier | Failed checks | Not run | Pixel incomplete |
| --- | ---: | ---: | ---: | ---: | ---: |
| [b007](../batches/phase4-scaled-b007/README.md) | 211 | 8 | 192 | 9 | 2 |
| [b008](../batches/phase4-scaled-b008/README.md) | 89 | 10 | 74 | 5 | 0 |
| Total | 300 | 18 | 266 | 14 | 2 |

Every complete pass has a dossier, including adverse catalogue evidence.
Failure denotes an automated recipe outcome, without an independently adjudicated
astrophysical classification. Unavailable inputs remain unresolved. Full reports
retain attempts, repair histories, errors and source coverage. The catalogue now
has **463 dossiers**; all new entries remain scientifically unclassified.
Progress and scientific assessment remain independent browsing axes.

## Prior reports and source concerns

A fresh exoplanet MCP batch check used the exact selected diagnostic periods,
a120arcsec cone and recorded source snapshots. Five dossiers are marked
`previously_reported`, with same-TIC, same-period Eumemic reports:

| TIC | Saved external label |
| --- | --- |
| 349897758 | planet_candidate |
| 120517801 | planet_candidate |
| 451110676 | false_positive |
| 425944720 | false_positive |
| 325244953 | false_positive |

These attributed external assessments do not automatically assign our own
disposition. Per-dossier MCP receipts preserve every match, source commit,
catalogue age, search scope and known gaps. No absent match establishes novelty
or cancels adverse evidence from the broader saved B roster.

- **TIC410395660:** native-TIC Gaia identity3551231212629997312 has a Gaia NSS
  SB1 solution at0.882arcsec, P11.195273988d versus signal11.194432972d; epoch
  comparison is unknown. The DB's indexed novelty search lacks NSS, so its
  no-match result does not override this binary concern.
- **TIC342784073 and TIC342784060:** matching registered period/timing,
  separated by6.2arcsec in shared pixels. Both remain possible sources of the
  same eclipse. Neither receives an automatic host claim.
- **TIC307256352:** Gaia EB at172.17arcsec,1:2 period ratio and nominally
  compatible epoch. **TIC325244953** retains more distant EB period-ratio
  associations with incompatible nominal epochs. Clock/host qualification
  remains open; the wider B roster complements the narrower MCP check.

Eleven additional owner-interest notes remain pending after input repair.
Earlier owner notes were first-time non-expert visual triage for conversations
with astronomers. No pending choice is fabricated, personal note text published,
or expert review inferred.

## Measurements and reproduction scope

All72PNG files are unchanged copies from the sealed final packets. Their bindings
include the exact selected ephemeris, native-product hashes and prepared-array
hash. A associations and neighbour measurements retain the registered ephemeris,
which may differ. Full LEO transit/trapezoid fits, marginal errors and catalogue
host parameters remain readable as conditional diagnostics.

The displayed fixed-hypothesis period/epoch errors and covariance are unavailable.
[Schema1.4](schema.md) records both errors and covariance as null together, with
explicit limits. It never borrows errors from a different fit. Duration error for
the fixed hypothesis is likewise unavailable. Null does not mean zero; these
values cannot forecast a calibrated observing window. Earlier schemas remain strict.

The release tier is **evidence inspection only**. Public validation checks saved
values, schema bookkeeping and hashes without rerunning the analysis. Raw FITS,
pixel cutouts and prepared arrays remain external. Scientific JSON is a derived
public projection with private storage locations removed; original source hashes
remain recorded. Release manifests identify the public source and package scope.

The dated b003 null comparison was2/1500 search survivors (0.133%; Wilson upper
endpoint0.485%) versus111/27653 searched stars (0.401%). Its conditional ratio
was roughly one third before binaries; the upper endpoint could not exclude
most/all initial survivors being false alarms. **This is not a reliability
estimate for the post-vetting18.** Their reliability remains unmeasured. See the
[original assumptions](phase4-local-review-2026-10-14.md#survey-wide-false-alarm-estimate).

Publication receipts record actual first Git disclosure and release times
separately. No detection date or Git author timestamp substitutes for public
disclosure, and no scientific priority is claimed.

## Immutable release receipts

[b007](https://github.com/brahle/exoplanet-candidates/releases/tag/phase4-scaled-b007-v0.1.0) was published2026-10-18T21:46:29Z; [b008](https://github.com/brahle/exoplanet-candidates/releases/tag/phase4-scaled-b008-v0.1.0) at21:46:31Z. Both are immutable and pin source501fe66df450095d624ce2093a1fa70b567e57fb. Their actual public assets were downloaded without authentication, all copied/derived hashes and selected dossiers verified, and frozen offline sync/catalogue/69tests passed in each fresh package. Capsules contain8+3validation fixtures and10+3fixtures respectively; those fixtures are not new candidates. First Git disclosure remains2026-10-18T21:40:41Z. Per-batch receipts and certificates distinguish these dates and scopes.
