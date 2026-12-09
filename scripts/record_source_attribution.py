"""Stage a reviewed nearby-EB source attribution as a new dossier version; never publishes."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import re

import catalogue
from export_batch import load, public, seal, sha, write


def checked_attribution(path):
    manifest = load(path.parent / 'manifest.json')
    if (manifest.get('ok') is not True or manifest['command'] != 'vet-eb-pixel-attribution'
            or manifest['outputs'].get(path.name) != sha(path)):
        raise ValueError('Unverified source-attribution review')
    for name, digest in manifest['outputs'].items():
        if sha(catalogue.inside(path.parent, name)) != digest:
            raise ValueError('Source-attribution review bytes changed')
    # public() drops storage-only keys and raises on embedded private references.
    return public(load(path)), manifest


def evidence_payload(report, manifest, signal_id, record, attribution_sha):
    signal = report['signals'][signal_id]
    eb = report['published_eb']
    return {
        'schema_version': '1.0',
        'signal_id': signal_id,
        'reviewed_utc': manifest['finished_utc'][:19] + 'Z',
        'review_type': 'automated',
        'reviewer': 'transit-search vet-eb-pixel-attribution',
        'source_run': manifest['run_id'],
        'source_revision': manifest['git']['commit'],
        'attribution_sha256': attribution_sha,
        'outcome': report['verdict']['signals'][signal_id],
        'mechanism': 'eclipse_on_another_star',
        'attributed_source': {'tic': eb['record']['tic'], 'period_d': eb['record']['period_d'],
                              'epoch_bjd': eb['record']['epoch_bjd'],
                              'catalogue_row': eb['raw_line'],
                              'source_key': eb['record']['source_key'],
                              'raw_row_number': eb['record']['raw_row_number'],
                              'extra_fields': eb['extra_fields'],
                              'citation': 'Kostov et al. 2025, ApJS 279, 50, '
                                          'doi:10.3847/1538-4365/ade2d8; CDS J/ApJS/279/50'},
        'signal': signal,
        'pixel_signal_id': report['pixel_signal_id'],
        'pixel_ephemeris': report['pixel_ephemeris'],
        'sectors': report['sectors'],
        'verdict': report['verdict'],
        'limits': report['limits'],
        'previous_assessment': copy.deepcopy(record['assessment']),
        'previous_novelty': copy.deepcopy(record['novelty']),
        'release': 'Staged locally; public release needs owner authorization.',
    }


def summary_text(payload):
    eb = payload['attributed_source']
    rows = ''.join(
        f'| {s["sector"]} | {s["camera"]}/{s["ccd"]} | {s["published_eb"]["centroid_distance_px"]:.2f} | '
        f'{min(t["centroid_distance_px"] for t in s["targets"].values()):.2f} | '
        f'{s["published_eb"]["implied_minimum_depth"]:.2f} |\n' for s in payload['sectors'])
    e = payload['signal']['ephemeris']
    return ('## Source attribution: neighbouring eclipsing binary\n\n'
            f'Reviewed {payload["reviewed_utc"]}. The dips are located on the published eclipsing '
            f'binary TIC {eb["tic"]} (Kostov et al. 2025, TESS Ten Thousand table 3, '
            f'Tmag {eb["extra_fields"]["tmag"]}, P {eb["period_d"]:.6f} d, '
            f'primary depth {eb["extra_fields"]["depth_primary_ppt"]:.0f} ppt), about 74 arcsec '
            'from this aperture target, not on the target.\n\n'
            'Difference-image centroids (LEO-vetter PRF fits, from the co-aperture signal '
            f'{payload["pixel_signal_id"]}, which shares these events):\n\n'
            '| Sector | Camera/CCD | Centroid to EB (px) | Centroid to targets (px) | Implied EB depth, lower bound |\n'
            '|---|---|---|---|---|\n' + rows +
            '\nNo fainter star near the centroid can supply the flux deficit, and the target '
            'positions show no significant deficit. Period differs from the published binary by '
            f'{e["fractional_period_difference"]:.1e} (fractional); the epoch agrees within '
            f'{abs(e["epoch_offset_duration"]):.3f} transit durations, and all '
            f'{e["event_train"].get("distinct_events", 0)} saved event centres fall within '
            f'{e["event_train"].get("maximum_abs_residual_duration", 0):.2f} durations of the '
            'published ephemeris (no published ephemeris errors, so not uncertainty-qualified).\n\n'
            'Assessment: **false positive, eclipse on another star.** Earlier assessment, novelty, '
            'measurements and first public disclosure are preserved in '
            '[the review record](evidence/source-attribution.json).\n\n')


def record_attribution(root, batch, path, signal_id):
    root = root.resolve()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', batch) or not re.fullmatch(r'tic-\d+-s\d{2,}', signal_id):
        raise ValueError('Unsafe batch or signal identity')
    report, manifest = checked_attribution(path)
    signal = report['signals'].get(signal_id)
    if signal is None or signal.get('source') != 'public_dossier':
        raise ValueError('Signal is not a reviewed public dossier')
    if report['verdict']['signals'][signal_id] != 'located_on_published_eb':
        raise ValueError('Review did not locate the signal on the published binary')
    folder = root / 'candidates' / signal_id
    evidence = folder / 'evidence/source-attribution.json'
    previous = catalogue.ROOT
    try:
        catalogue.ROOT = root
        record = load(folder / 'candidate.json')
        catalogue.validate(record, folder)
        if evidence.exists():
            old = load(evidence)
            if (old['attribution_sha256'] != sha(path) or old['source_run'] != manifest['run_id']
                    or record['assessment']['disposition'] != 'false_positive'):
                raise ValueError('Changed source attribution needs a new review/version')
            return {'signal_id': signal_id, 'updated': False}
        if (sha(folder / 'candidate.json') != signal['candidate_sha256'] or
                sha(folder / 'evidence-manifest.json') != signal['evidence_manifest_sha256']):
            raise ValueError('Dossier changed since the reviewed input')
        if record['assessment']['disposition'] != 'unclassified_transit_like_signal':
            raise ValueError('Only an unclassified signal can take this amendment')
        payload = evidence_payload(report, manifest, signal_id, record, sha(path))
        reason = (f'Difference-image centroids in sectors {", ".join(map(str, report["verdict"]["agreeing_sectors"]))} '
                  f'lie on published EB TIC {payload["attributed_source"]["tic"]}, '
                  'more than 3 pixels from this target; see evidence/source-attribution.json.')
        updated = copy.deepcopy(record)
        major, minor, _ = map(int, updated['version'].split('.'))
        updated['version'] = f'{major}.{minor + 1}.0'
        updated['assessment']['disposition'] = 'false_positive'
        updated['assessment']['source_localisation'] = {
            'status': 'contradicted', 'reason': reason,
            'evidence': ['evidence/source-attribution.json']}
        updated['novelty'].update(status='previously_reported', checked_utc=payload['reviewed_utc'])
        updated['novelty']['evidence'].append('evidence/source-attribution.json')
        updated['novelty']['limits'] = [
            'The eclipses belong to a published eclipsing binary on a neighbouring TIC.',
            'Earlier dated no-match checks remain historical evidence.',
        ]
        updated['evidence'].append('evidence/source-attribution.json')
        updated['provenance']['runs']['source_attribution'] = manifest['run_id']
        updated['provenance']['source_revisions']['source_attribution'] = manifest['git']['commit']
        updated['history'].append({
            'date': payload['reviewed_utc'][:10], 'version': updated['version'],
            'change': 'Reviewed pixel source attribution: dips located on published EB TIC '
                      f'{payload["attributed_source"]["tic"]}; disposition false_positive, '
                      'novelty previously_reported. Measurements and first disclosure preserved.'})
        catalogue.schema_validator().validate(updated)

        write(folder / 'candidate.json', updated)
        write(evidence, payload)
        vetting_path = folder / 'vetting.json'
        if vetting_path.exists():
            vetting = load(vetting_path)
            vetting['scientific_assessment'].update(
                status='false_positive', planet_probability=None,
                basis='Reviewed pixel attribution places the dips on a neighbouring published '
                      'eclipsing binary.',
                review_evidence=['evidence/source-attribution.json'])
            vetting['open_requirements'] = [r for r in vetting['open_requirements']
                                            if r != 'calibrated_source_attribution']
            vetting['evidence'].append({'path': 'evidence/source-attribution.json',
                                        'sha256': sha(evidence)})
            write(vetting_path, vetting)
        text = summary_text(payload)
        novelty = folder / 'NOVELTY.md'
        novelty.write_text('# Dated source review\n\n' + text +
                           '## Earlier dated checks (superseded current status)\n\n' + novelty.read_text())
        readme = folder / 'README.md'
        original = readme.read_text()
        split = original.find('\n\n')
        readme.write_text(original[:split] + '\n\n' + text.rstrip('\n') + original[split:])
        old = load(folder / 'evidence-manifest.json')
        seal(folder, {f['path']: f['source_sha256'] for f in old['files'] if 'source_sha256' in f})
        catalogue.validate(load(folder / 'candidate.json'), folder)
        (root / 'catalogue.json').write_bytes(catalogue.index_bytes(catalogue.records()))
        receipt = {'signal_id': signal_id, 'source_run': manifest['run_id'],
                   'source_revision': manifest['git']['commit'], 'attribution_sha256': sha(path),
                   'previous_version': record['version'], 'version': updated['version'],
                   'previous_manifest_sha256': signal['evidence_manifest_sha256'],
                   'amended_manifest_sha256': sha(folder / 'evidence-manifest.json'),
                   'first_public_utc': record['publication']['first_public_utc'],
                   'state': 'local_pending_owner_authorization'}
        write(root / 'batches' / batch / 'source-attribution' / f'{signal_id}.json', receipt)
        return {**receipt, 'updated': True}
    finally:
        catalogue.ROOT = previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--batch', required=True)
    parser.add_argument('--attribution', type=Path, required=True)
    parser.add_argument('--signal-id', required=True)
    args = parser.parse_args()
    print(json.dumps(record_attribution(args.root, args.batch, args.attribution, args.signal_id)))


if __name__ == '__main__':
    main()
