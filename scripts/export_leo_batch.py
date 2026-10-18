"""Export sealed LEO evidence packets and a conserved batch ledger; never publish."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil

from export_batch import load, seal, sha, write
import vetting
from vetting import safe_public

FORMAT = 'leo-evidence-v1'
UNKNOWN_COVARIANCE = 'Unavailable for the selected fixed diagnostic ephemeris; no covariance inferred.'
VIEWS = ('folded', 'sectors', 'odd-even', 'secondary')


def vetting_record(folder, p, item):
    """Record partial work and existing warnings without scientific adjudication."""
    sid = p['signal_id']; checked = item['fresh_mcp']['checked_utc']
    binary = any(m.get('period_matches') and m.get('source') in {'gaia_nss','gaia_eb','tess_eb','vsx'}
                 for m in p['catalogue']['matches'])
    adverse = [m for m in item['fresh_mcp']['result'].get('near_matches', [])
               if m.get('disposition') == 'false_positive']
    finding = dict(signal_id=sid, assessed_utc=checked,
        screen=dict(priority='incomplete_diagnostics',all_joined_checks_available=False),
        lightcurve=dict(flags={}), catalogues=dict(binary_catalogue_warning=binary,ruwe_warning=False,
        coverage='Saved ten-source B roster and fresh120arcsec MCP response; no calibrated catalogue completeness or host exclusion.'),
        external_report=adverse, source_warning_reviewed=False,
        a_associations=len(p['stage_a']['associations']),
        limits=['LEO tests passed, but source attribution, clocks, reliability and expert review remain unqualified.',
                'A association is not an on-target or off-target adjudication.'],
        source_run=item['source_run'])
    write(folder / 'evidence/vetting-findings.json', finding)
    stages = dict.fromkeys(vetting.STAGES,'not_started');stages.update(screening='partial',source_vetting='partial')
    data = dict(schema_version='1.1',signal_id=sid,assessed_utc=checked,
        progress=dict(stage='source_vetting',stages=stages),
        scientific_assessment=dict(status='unclassified',planet_probability=None,
            basis='Complete LEO recipe execution, with remaining source/timing/physical/reliability qualification unresolved.',review_evidence=[]),
        initial_screen=dict(outcome='incomplete',all_checks_available=False),warnings=vetting.warning_codes(finding),
        open_requirements=['calibrated_source_attribution','timing_consistency','qualified_physical_scenarios',
                           'astrophysical_FPP_NFPP','full_search_reliability','scientific_classification_review'],
        evidence=[dict(path='evidence/vetting-findings.json',sha256=sha(folder/'evidence/vetting-findings.json'))])
    write(folder / 'vetting.json',data)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def public_science(value):
    """Remove private storage locations, retaining numerical results and error causes."""
    if isinstance(value, dict):
        return {k: public_science(v) for k, v in value.items()
                if k not in {'source_refs', 'prepared', 'intake', 'registration'}}
    if isinstance(value, list):
        return [public_science(v) for v in value]
    if isinstance(value, str):
        value = re.sub(r'(?:/Users/|/home/|/private/|/tmp/)[^\s\"\'<>;,\]\}]+',
                       lambda m: Path(m.group()).name, value)
        value = re.sub(r'(?:ivanka|dubravka)(?:[.\w-]*)(?::\d+)?', 'verifier-host', value, flags=re.I)
        value = re.sub(r'https?://(?:nexus|gitea)\.brahle\.com[^\s\"\'<>]*',
                       '[private workflow reference removed]', value)
    return value


def check_bundle(data):
    if data.get('format') != FORMAT or not re.fullmatch(r'phase4-scaled-b\d{3}', data.get('batch', '')):
        raise ValueError('Unsupported LEO publication bundle')
    rows, packets = data['rows'], data['packets']
    if len(rows) != data['count'] or len({r['signal_id'] for r in rows}) != len(rows):
        raise ValueError('Batch identity/count conservation failed')
    if any(r['batch'] != data['batch'] for r in rows):
        raise ValueError('Cross-batch row')
    selected = {r['signal_id'] for r in rows if r['outcome'] == 'complete_pass'}
    if len({p['packet']['signal_id'] for p in packets}) != len(packets) or selected != {p['packet']['signal_id'] for p in packets}:
        raise ValueError('Every complete pass needs exactly one packet')
    for item in packets:
        p = item['packet']
        if (p['leo']['outcome'] != 'complete_pass' or p['leo']['batch'] != data['batch']
                or p.get('development') is not False or p.get('final_packet') is not True):
            raise ValueError('Unsealed, development or inconsistent packet')
        if p['signal_id'] != p['leo']['signal_id'] or set(item['images']) != set(VIEWS):
            raise ValueError('Packet identity or four-view binding differs')
        if p['diagnostic_ephemeris'] != p['figure_manifest']['ephemeris']:
            raise ValueError('Figures use another ephemeris')
        for name, image in item['images'].items():
            if sha(Path(image['path'])) != image['sha256'] or image['sha256'] != p['figure_manifest']['images'][name]:
                raise ValueError('Figure bytes changed')
        safe_public(p)
    safe_public(rows)
    return selected


def dossier(root, item, date):
    p = item['packet']; leo = p['leo']; seed = leo['signal']; ep = p['diagnostic_ephemeris']
    identifier = p['signal_id']; tic = str(seed['tic'])
    if not re.fullmatch(r'tic-\d+-s\d{2}', identifier) or not identifier.startswith(f'tic-{tic}-'):
        raise ValueError('Unsafe or inconsistent stable signal identity')
    folder = root / 'candidates' / identifier
    if folder.exists():
        raise ValueError('Refusing to overwrite an earlier dossier')
    folder.mkdir(parents=True)
    for key, filename in [('leo', 'leo.json'), ('catalogue', 'catalogues.json'), ('stage_a', 'stage-a.json'),
                          ('native_qlp_snr', 'native-qlp-snr.json'), ('figure_manifest', 'figure-manifest.json')]:
        write(folder / 'evidence' / filename, p[key])
    write(folder / 'evidence/scopes.json', dict(selected_diagnostic_ephemeris=ep,
          registered_ephemeris=p['stage_a']['registered_ephemeris'],
          native_snr_ephemeris=p['stage_a']['native_snr_ephemeris'],
          ephemeris_status=p['ephemeris_status'], limits=p['limits'],
          r2_history=p.get('r2_history')))
    provenance = {k: item[k] for k in ['source_packet_sha256', 'source_manifest_sha256', 'source_run', 'sources']}
    write(folder / 'evidence/source-provenance.json', provenance)
    write(folder / 'evidence/release-catalogue-check.json', item['fresh_mcp'])
    for name, source in item['images'].items():
        target = folder / 'evidence/figures' / (name + '.png'); target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source['path'], target)
    write(folder / 'inputs.json', dict(products=p['selected_products'], product_selection=leo['product_selection'],
          prepared_sha256=p['figure_manifest']['prepared_sha256'],
          conventions='Selected native TESS flux and exact saved LEO arrays; BJD_TDB offset2457000; figures use the saved fixed diagnostic ephemeris.',
          limits='Raw FITS and prepared arrays are not bundled; filenames, public download URLs and hashes are retained.'))
    write(folder / 'analysis-settings.json', dict(
          disclosure_rule='Every complete LEO1.2.0 recipe pass in this sealed batch; known-source hypotheses are retained, not screened out.',
          interpretation='Evidence record selection, not a planet probability or scientific promotion.',
          original_assessment_sha256=item['source_packet_sha256'],
          assessment_identity_kind='Exact saved final evidence packet JSON SHA256; not the older reusable-verifier assessment format.',
          numerical_recipe='LEO-vetter1.2.0 upstream default tests, TESS-SPOC preferred with QLP fallback; no new numerical fit in this export.',
          uncertainty_method=UNKNOWN_COVARIANCE,
          physical_fits='All saved transit/trapezoid parameters and marginal errors remain in evidence/leo.json; they are conditional diagnostics, not source-qualified physical inference.'))
    metrics = leo['metrics']; depth = metrics['dep'] * 1e6; depth_error = metrics.get('err')
    depth_error = depth_error * 1e6 if depth_error is not None and depth_error > 0 else None
    sectors = sorted({int(x['sector']) for x in p['selected_products']})
    limits = ['Unclassified evidence record; a complete recipe pass does not identify the eclipsing star or establish a planet.',
              'Ephemeris uncertainty unavailable for this fixed diagnostic hypothesis; covariance is null, not zero.',
              'Duration uncertainty unavailable for the selected fixed hypothesis; marginal errors of different LEO fits are not substituted.',
              'Depth is the saved LEO fixed-window estimate; its error is conditional and uncalibrated.',
              'Catalogue, association and neighbour diagnostics retain their own registered-ephemeris scope; source, clock and reliability qualification remain open.']
    if depth_error is None: limits.append('Depth uncertainty unavailable.')
    gaia = p['catalogue'].get('target_gaia_association', {})
    gaia_ids = gaia.get('source_ids', [])
    gaia_id = str(gaia_ids[0]) if gaia.get('status') == 'exact_unique_native_tic' and len(gaia_ids) == 1 else None
    record = dict(schema_version='1.4', id=identifier, version='0.1.0',
        title=f'TIC {tic}: unclassified {ep["period_d"]:.8f}-day diagnostic signal',
        target=dict(tic=tic, gaia_dr3=gaia_id, aliases=['TIC ' + tic], coordinates=dict(
            ra_deg=seed['ra_deg'], dec_deg=seed['dec_deg'], frame='ICRS', epoch='J2000',
            provenance='Saved native-TIC target identity; catalogue target is not a verified eclipsed host.')),
        signal=dict(period_d=dict(value=ep['period_d'], error=None),
            epoch_btjd=dict(value=ep['epoch_bjd_tdb']-2457000, error=None), epoch_bjd_tdb=ep['epoch_bjd_tdb'],
            bjd_offset=2457000, time_scale='TDB', covariance_epoch_period_d2=None,
            covariance_method=UNKNOWN_COVARIANCE, duration_h=dict(value=ep['duration_h'], error=None),
            depth_ppm=dict(value=depth, error=depth_error),
            model='Fixed selected LEO diagnostic ephemeris and box-window depth; separate conditional transit/trapezoid fits are retained verbatim as diagnostics.',
            sectors=sectors, covered_events=int(metrics['N_transit']), limits=limits),
        assessment=dict(disposition='unclassified_transit_like_signal',
            source_localisation=dict(status='unresolved', reason='LEO pixel-test pass is not calibrated host attribution; A/B associations and shared pixels remain relevant.', evidence=['evidence/leo.json','evidence/stage-a.json','evidence/catalogues.json']),
            timing_consistency=dict(status='unresolved', reason='Fixed ephemeris diagnostic, with unavailable covariance and unqualified independent clocks.', evidence=['evidence/scopes.json'])),
        novelty=dict(status='unresolved', checked_utc=item['catalogue_checked_utc'], evidence=['evidence/catalogues.json','NOVELTY.md'],
            limits=['Catalogue association is distinct from source attribution and discovery priority.', 'Saved roster coverage and epoch limitations are explicit; no exhaustive literature or proper-motion reconciliation claimed.']),
        provenance=dict(analysis_date=date, source_revisions={'leo_checkout':item['sources']['leo']['source_revision']},
            runs={'leo':item['sources']['leo']['run_id'], 'final_packet':item['source_run']}, input_lock='inputs.json'),
        reproducibility=dict(level='evidence_inspection', command='uv sync --frozen && uv run python scripts/catalogue.py check',
            limits=['Inspect saved diagnostics and exact image bytes; no fresh numerical rerun.', 'Raw FITS, prepared arrays and full upstream execution environment are external.'],
            requirements_for_numerical_release=['Provide exact input bytes, actual deployed analysis source and frozen environment, then verify a clean public-input numerical rerun.']),
        publication=dict(state='draft', first_public_utc=None, release_url=None, doi=None, authors=['Bruno Rahle']),
        evidence=[], history=[dict(date=date, version='0.1.0', change='Initial final-LEO evidence-inspection record; unclassified, with all saved source warnings retained.')])
    same_star_reports = [m for m in item['fresh_mcp']['result'].get('near_matches', [])
                         if str(m.get('tic_id')) == tic and m.get('match_reason') == 'period_match']
    record['novelty']['checked_utc'] = item['fresh_mcp']['checked_utc']
    record['novelty']['evidence'].append('evidence/release-catalogue-check.json')
    if same_star_reports:
        record['novelty']['status'] = 'previously_reported'
    catalogue_matches = sum(bool(m.get('period_matches')) for m in p['catalogue']['matches'])
    a_count = len(p['stage_a']['associations'])
    important = ('**Binary concern:** Gaia NSS SB1 source3551231212629997312 matches the native TIC identity and signal period (epoch comparison unknown).\n\n' if tic == '410395660' else '')
    if tic == '342784073': important += '**Shared signal:** TIC342784060,6.2arcsec away, has matching period/timing. Both stars remain possible sources.\n\n'
    if same_star_reports:
        important += '**Previously reported:** ' + '; '.join(
            ', '.join(m['sources']) + ' labels the matching signal ' + str(m['disposition'])
            for m in same_star_reports) + '. Those external assessments are retained without inventing our own adjudication.\n\n'
    (folder / 'README.md').write_text(f'''# TIC {tic} / {identifier.rsplit('-', 1)[1].upper()}

**Unclassified transit-like signal — evidence inspection only.** All default LEO recipe checks completed and passed. Source attribution, reliability and planetary interpretation remain open.

{important}Selected diagnostic P={ep['period_d']:.12g} d; T0={ep['epoch_bjd_tdb']:.12f} BJD_TDB; duration={ep['duration_h']:.8g} h. Ephemeris covariance and corresponding errors are unavailable for this fixed hypothesis. They are not borrowed from a different fitted model. Depth={depth:.5g} ppm from the saved fixed-window diagnostic, across {len(sectors)} selected sectors and {record['signal']['covered_events']} events.

Saved B evidence has {catalogue_matches} period-ratio match(es); A has {a_count} association(s). Read [catalogue evidence](evidence/catalogues.json), [A associations and neighbour depths](evidence/stage-a.json) and their [ephemeris scopes](evidence/scopes.json). Matching and missing matches do not determine the source. Your visual-interest review is not an expert scientific assessment; this publication records no new owner note.

## Diagnostic views

![Primary fold](evidence/figures/folded.png)
![Every selected sector](evidence/figures/sectors.png)
![Odd and even cycles](evidence/figures/odd-even.png)
![Full-cycle and secondary view](evidence/figures/secondary.png)

These images are copied byte-for-byte from the sealed final packet. Their [binding](evidence/figure-manifest.json) includes the exact selected ephemeris, native product hashes and prepared-array hash. Display errors are conditional and uncalibrated. [All LEO metrics, fitted shapes, marginal errors, test outcomes and pixel diagnostics](evidence/leo.json) remain available, including catalogue host parameters used by the recipe. They do not constitute a source-qualified physical interpretation.

[Inputs](inputs.json) · [Settings](analysis-settings.json) · [Novelty and limitations](NOVELTY.md) · [Reproduction scope](REPRODUCIBILITY.md).
''')
    (folder / 'NOVELTY.md').write_text(f'# Dated catalogue evidence\n\nSaved ten-source B roster checked {item["catalogue_checked_utc"]}. Every saved match, source coverage status, period/harmonic ratio, epoch comparison and native-TIC Gaia association is retained in [catalogues.json](evidence/catalogues.json). Stage A associations and neighbour measurements retain the registered ephemeris, which can differ from the figure ephemeris. Literature completeness and any unestablished novelty remain unresolved. No absent match is interpreted as a discovery or host-identification claim.\n')
    with (folder / 'NOVELTY.md').open('a') as output:
        output.write(f'\nA fresh exoplanet MCP batch check at the exact selected diagnostic period was recorded {item["fresh_mcp"]["checked_utc"]}, using a120arcsec cone. Its complete [response](evidence/release-catalogue-check.json) includes source snapshots and known gaps. Same-TIC same-period indexed reports: {len(same_star_reports)}. Such reports mark this dossier previously_reported; otherwise novelty stays unresolved. An indexed no-match never cancels adverse evidence from the broader B roster, Gaia NSS or Stage A.\n')
    (folder / 'REPRODUCIBILITY.md').write_text('# Evidence inspection\n\nRun `uv sync --frozen && uv run python scripts/catalogue.py check` and `uv run python -m unittest discover -s tests`. These validate structured values, bookkeeping and artifact hashes. They do not repeat LEO or establish scientific validity. Exact raw FITS, pixel cutouts and prepared arrays remain external; source-product identifiers and hashes are retained. Scientific JSON is a derived public projection with private storage locations removed. Figures are unchanged copies. The release manifest records the public source commit.\n')
    vetting_record(folder,p,item)
    record['evidence'] = sorted(str(x.relative_to(folder)) for x in folder.rglob('*') if x.is_file())
    safe_public(record)
    write(folder / 'candidate.json', record)
    seal(folder, {}, identifier)
    return record


def export(root, bundle_path):
    data = load(bundle_path); selected = check_bundle(data)
    folder = root / 'batches' / data['batch']
    if folder.exists(): raise ValueError('Refusing to replace an immutable batch')
    folder.mkdir(parents=True)
    date = data['analysis_date']
    report = dict(format=FORMAT, batch=data['batch'], rows=data['rows'], sources=data['sources'],
                  selection='Every complete LEO1.2.0 recipe pass, including catalogue/source warnings; no stronger classification.',
                  missing_owner_notes=data['missing_owner_notes'])
    write(folder / 'report.json', report); report_sha = sha(folder / 'report.json')
    rows = [dict(row_id=r['signal_id'], signal_id=r['signal_id'], route='provisional_signal_record' if r['signal_id'] in selected else 'ledger_only',
                 leo_outcome=r['outcome']) for r in data['rows']]
    records = [dossier(root, p, date) for p in data['packets']]
    write(folder / 'outcomes.json', dict(format=FORMAT, batch=data['batch'], count=len(rows),
          report_sha256=report_sha, routes=dict(Counter(r['route'] for r in rows)), outcomes=rows))
    write(folder / 'reviews.json', dict(format=FORMAT, report_sha256=report_sha,
          review_type='automated_evidence_integrity', reviewer='Codex',
          limits='Checks saved evidence/source/figure bindings only; no owner interest choice or expert scientific disposition.',
          records=[dict(signal_id=p['packet']['signal_id'], source_packet_sha256=p['source_packet_sha256'], disposition='unclassified_transit_like_signal') for p in data['packets']]))
    for name in ['outcomes.json','reviews.json','report.json']:safe_public(load(folder / name))
    counts = Counter(r['outcome'] for r in data['rows'])
    (folder / 'README.md').write_text(f'''# {data['batch']}

{len(rows)} registered signals: {dict(counts)}. **{len(records)} complete recipe passes** are published as unclassified evidence dossiers. All other outcomes remain in the [complete ledger](outcomes.json) and [scientific report](report.json), including failed checks, unavailable inputs, catalogue coverage gaps and R2 histories. A failure is a recipe outcome, not an independently adjudicated astrophysical classification.

This batch used the final LEO1.2.0 default recipe, not the older reusable-verifier disclosure rule. Catalogue associations are retained even when all LEO tests pass. Scientific assessment, source attribution, clocks and reliability remain unresolved. There are {data['missing_owner_notes']} additional visual-interest notes pending in this batch; no choice is inferred. Prior owner notes are non-expert visual triage, not validation.

The survey null-control result was2/1500 initial survivors (0.133%; Wilson upper endpoint0.485%), versus111/27653 real targets (0.401%) at the dated b003 frontier: roughly one third conditional on representative controls, before binaries. The upper endpoint could not rule out most/all initial survivors being false alarms. **This is not a reliability estimate for these post-vetting dossiers.** See the [earlier qualifications](../../docs/phase4-local-review-2026-10-14.md#survey-wide-false-alarm-estimate).

## Dossiers

''' + '\n'.join(f'- [{r["id"]}](../../candidates/{r["id"]}/README.md)' for r in records) + '\n\nReproduction tier: evidence inspection only. Exact image bytes and derived scientific JSON are public; raw numerical inputs are external. Disclosure/release dates are recorded from GitHub after the actual publication.\n')
    return dict(batch=data['batch'], outcomes=len(rows), dossiers=len(records), outcome_counts=dict(counts))


def release_records(root, folder, outcomes, catalogue):
    rows = outcomes['outcomes']; report = load(folder / 'report.json'); review = load(folder / 'reviews.json')
    if (outcomes['batch'] != folder.name or len(rows) != outcomes['count']
            or len({r['signal_id'] for r in rows}) != len(rows)
            or dict(Counter(r['route'] for r in rows)) != outcomes['routes']
            or sha(folder / 'report.json') != outcomes['report_sha256']
            or review['report_sha256'] != outcomes['report_sha256']):
        raise ValueError('LEO release conservation or report binding failed')
    ledger = {r['signal_id']: r for r in report['rows']}
    if len(ledger) != len(rows) or any(ledger[r['signal_id']]['outcome'] != r['leo_outcome'] for r in rows):
        raise ValueError('LEO report/ledger mismatch')
    selected = {r['signal_id'] for r in rows if r['route'] == 'provisional_signal_record'}
    if selected != {r['signal_id'] for r in report['rows'] if r['outcome'] == 'complete_pass'}:
        raise ValueError('LEO release must include every complete pass only')
    reviewed = {r['signal_id']: r for r in review['records']}
    if len(reviewed) != len(review['records']) or set(reviewed) != selected:
        raise ValueError('LEO review/selection mismatch')
    records = []
    for signal_id in sorted(selected):
        record = catalogue[signal_id]; dossier_path = root / 'candidates' / signal_id
        original = load(dossier_path / 'evidence/source-provenance.json')
        if (record['assessment']['disposition'] != 'unclassified_transit_like_signal'
                or record['reproducibility']['level'] != 'evidence_inspection'
                or reviewed[signal_id]['disposition'] != record['assessment']['disposition']
                or reviewed[signal_id]['source_packet_sha256'] != original['source_packet_sha256']):
            raise ValueError('LEO dossier/review/source mismatch')
        records.append(record)
    if not records: raise ValueError('No complete LEO passes')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--bundle', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.root, args.bundle)))
