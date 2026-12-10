"""Stage a reviewed nearby-EB source attribution as a new amendment batch; never publishes."""
from __future__ import annotations

import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil

import catalogue
from export_batch import load, public, seal, sha, write

FORMAT = 'source-attribution-amendment-v1'
ROUTE = 'source_attribution_amendment'
EVIDENCE = 'evidence/source-attribution.json'
BATCH = re.compile(r'[A-Za-z0-9_-]+')


def review_identity(review):
    body = {k: v for k, v in review.items() if k not in {'review_id', 'reviewed_utc'}}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def scientific_digest(folder, version):
    """Everything a later disclosure/release receipt may not change."""
    record = load(folder / 'candidate.json')
    cut = next(i for i, h in enumerate(record['history']) if h['version'] == version) + 1
    body = {'record': {k: v for k, v in record.items() if k not in {'version', 'history', 'publication'}},
            'history': record['history'][:cut],
            'publication': {k: v for k, v in record['publication'].items()
                            if k not in {'state', 'release_url', 'doi'}},
            'files': {f['path']: f['sha256'] for f in load(folder / 'evidence-manifest.json')['files']
                      if f['path'] not in {'candidate.json', 'publication-receipt.json'}}}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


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


def released_ledger(root, batch, signal_id):
    """The immutable lock of the release that currently carries the signal."""
    if not BATCH.fullmatch(batch):
        raise ValueError('Unsafe batch identity')
    folder = root / 'batches' / batch
    if not (folder / 'release-manifest.json').is_file():
        raise ValueError('Only a signal from a released batch can take this amendment')
    manifest = load(folder / 'release-manifest.json')
    if (manifest['batch'] != batch or sha(folder / 'reviews.json') != manifest['review_document_sha256']
            or sha(folder / 'outcomes.json') != manifest['outcomes_sha256']):
        raise ValueError('Released batch ledger changed after its immutable release')
    locked = {r['id']: r['version'] for r in manifest['records']}
    if signal_id not in locked:
        raise ValueError('Signal is not a selected record of the released batch')
    lock = {'batch': batch, 'release_tag': manifest['release_tag'],
            'release_manifest_sha256': sha(folder / 'release-manifest.json'),
            'review_document_sha256': manifest['review_document_sha256'],
            'outcomes_sha256': manifest['outcomes_sha256']}
    return lock, locked[signal_id], load(folder / 'reviews.json')


def evidence_payload(report, manifest, signal_id, record, attribution_sha, review, batch, prior):
    signal = report['signals'][signal_id]
    eb = report['published_eb']
    return {
        'schema_version': '1.1',
        'signal_id': signal_id,
        'reviewed_utc': review['reviewed_utc'],
        'review_type': review['review_type'],
        'reviewer': review['reviewer'],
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
        'previous_version': record['version'],
        'previous_assessment': copy.deepcopy(record['assessment']),
        'previous_novelty': copy.deepcopy(record['novelty']),
        'prior_dossier': prior,
        'amendment_batch': batch,
        'review': review,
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
            'Assessment: **false positive, eclipse on another star.** Measurements and first public '
            f'disclosure are unchanged. Version {payload["previous_version"]} is archived unchanged in '
            f'[{payload["prior_dossier"]}]({payload["prior_dossier"]}/README.md); the '
            '[review record](evidence/source-attribution.json) keeps its assessment and novelty. '
            f'Amendment ledger: batch `{payload["amendment_batch"]}`.\n\n')


def batch_readme(batch, rows):
    lines = ''.join(f'| [{r["signal_id"]}](../../candidates/{r["signal_id"]}/README.md) | '
                    f'{r["previous_version"]} | {r["version"]} | `{r["amends"]["release_tag"]}` |\n'
                    for r in rows)
    return (f'# {batch}: source-attribution amendments\n\n'
            'Reviewed pixel source attributions for dossiers that were already released. The original '
            'batch ledgers and releases are unchanged; this ledger and [its reviews](reviews.json) bind '
            'each new dossier version to the attribution run and to the release it amends.\n\n'
            '| Signal | Previous version | Amended version | Amended release |\n|---|---|---|---|\n'
            + lines)


def release_records(root, folder, outcomes, records):
    """Selected records of an amendment batch; called by batch_release.batch_records."""
    rows = outcomes['outcomes']
    reviews_doc = load(folder / 'reviews.json')
    if (outcomes['batch'] != folder.name or reviews_doc.get('format') != FORMAT
            or len(rows) != outcomes['count'] or len({r['signal_id'] for r in rows}) != len(rows)
            or dict(Counter(r['route'] for r in rows)) != outcomes['routes'] or set(outcomes['routes']) != {ROUTE}):
        raise ValueError('Amendment ledger does not conserve its records')
    reviews = {}
    for review in reviews_doc['reviews']:
        if review_identity(review) != review['review_id'] or review['signal_id'] in reviews:
            raise ValueError('Invalid or duplicate amendment review')
        reviews[review['signal_id']] = review
    if set(reviews) != {r['signal_id'] for r in rows}:
        raise ValueError('Amendment reviews and ledger differ')
    # A batch-evidence package is a subset and need not carry the amended batch's lock.
    packaged = (root / 'package-provenance/scope.json').is_file()
    chosen = []
    for row in rows:
        sid, review = row['signal_id'], reviews[row['signal_id']]
        amended = row['amends']
        if not packaged or (root / 'batches' / amended['batch'] / 'release-manifest.json').exists():
            lock, version, _ = released_ledger(root, amended['batch'], sid)
            if lock != amended or version != row['released_version']:
                raise ValueError('Amended release differs from its immutable lock')
        record = records.get(sid)
        dossier = root / 'candidates' / sid
        if record is None or not (dossier / EVIDENCE).is_file():
            raise ValueError('Amended dossier is missing')
        saved = load(dossier / EVIDENCE)
        if (review['review_id'] != row['review_id'] or saved.get('review') != review
                or sha(dossier / EVIDENCE) != row['evidence_sha256']
                or sha(catalogue.inside(dossier, row['prior_dossier'] + '/evidence-manifest.json'))
                != row['previous_manifest_sha256']
                or record['version'].rsplit('.', 1)[0] != row['version'].rsplit('.', 1)[0]
                or record['publication']['first_public_utc'] != row['first_public_utc']
                or scientific_digest(dossier, row['version']) != row['scientific_sha256']):
            raise ValueError('Amended dossier differs from its amendment ledger')
        if (review['disposition'] != record['assessment']['disposition'] or
                review['publication_tier'] != 'evidence_inspection' or
                record['reproducibility']['level'] != 'evidence_inspection'):
            raise ValueError('Record, review and release tier disagree')
        chosen.append(record)
    if not chosen:
        raise ValueError('No selected signal records; retain the outcome ledger without a release')
    return chosen


def record_attribution(root, batch, amends, path, signal_id):
    root = root.resolve()
    if (not BATCH.fullmatch(batch) or not BATCH.fullmatch(amends) or batch == amends
            or not re.fullmatch(r'tic-\d+-s\d{2,}', signal_id)):
        raise ValueError('Unsafe batch or signal identity')
    report, manifest = checked_attribution(path)
    signal = report['signals'].get(signal_id)
    if signal is None or signal.get('source') != 'public_dossier':
        raise ValueError('Signal is not a reviewed public dossier')
    if report['verdict']['signals'][signal_id] != 'located_on_published_eb':
        raise ValueError('Review did not locate the signal on the published binary')
    out = root / 'batches' / batch
    if (out / 'release-manifest.json').exists() or (out / 'publication-receipt.json').exists():
        raise ValueError('Released or disclosed ledgers are immutable; stage a new amendment batch')
    if out.exists() and load(out / 'outcomes.json').get('format') != FORMAT:
        raise ValueError('Amendments need their own amendment batch, not an existing batch ledger')
    outcomes = load(out / 'outcomes.json') if out.exists() else {
        'format': FORMAT, 'batch': batch, 'count': 0, 'routes': {}, 'outcomes': []}
    reviews_doc = load(out / 'reviews.json') if out.exists() else {
        'schema_version': 1, 'format': FORMAT, 'reviews': []}
    folder = root / 'candidates' / signal_id
    evidence = folder / EVIDENCE
    previous_root = catalogue.ROOT
    try:
        catalogue.ROOT = root
        record = load(folder / 'candidate.json')
        catalogue.validate(record, folder)
        existing = next((r for r in outcomes['outcomes'] if r['signal_id'] == signal_id), None)
        if existing or evidence.exists():
            if (not existing or not evidence.exists() or existing['attribution_sha256'] != sha(path)
                    or existing['source_run'] != manifest['run_id']
                    or sha(evidence) != existing['evidence_sha256']):
                raise ValueError('Changed source attribution needs a new review/version')
            return {'signal_id': signal_id, 'updated': False}
        if (sha(folder / 'candidate.json') != signal['candidate_sha256'] or
                sha(folder / 'evidence-manifest.json') != signal['evidence_manifest_sha256']):
            raise ValueError('Dossier changed since the reviewed input')
        if record['assessment']['disposition'] != 'unclassified_transit_like_signal':
            raise ValueError('Only an unclassified signal can take this amendment')
        lock, released_version, released_reviews = released_ledger(root, amends, signal_id)
        if not (record['publication'].get('release_url') or '').endswith('/' + lock['release_tag']):
            raise ValueError('Amend the release that currently carries this dossier')
        previous_review = next((r for r in released_reviews.get('reviews', released_reviews.get('records', []))
                                if r['signal_id'] == signal_id), None)
        if previous_review is None:
            raise ValueError('Released batch has no review for this signal')
        prior = 'evidence/prior-v' + record['version']
        reviewed = manifest['finished_utc'][:19] + 'Z'
        reason = (f'Difference-image centroids in sectors {", ".join(map(str, report["verdict"]["agreeing_sectors"]))} '
                  f'lie on published EB TIC {report["published_eb"]["record"]["tic"]}, '
                  'more than 3 pixels from this target; see evidence/source-attribution.json.')
        review = {'schema_version': 1, 'signal_id': signal_id, 'disposition': 'false_positive',
                  'planet_candidate_eligible': False, 'publication_tier': 'evidence_inspection',
                  'review_type': 'automated', 'reviewer': 'transit-search vet-eb-pixel-attribution',
                  'reason': reason, 'source_run': manifest['run_id'],
                  'source_revision': manifest['git']['commit'], 'attribution_sha256': sha(path),
                  'amends_release_tag': lock['release_tag'],
                  'previous_review_id': previous_review.get('review_id'),
                  'previous_disposition': previous_review['disposition'],
                  'previous_manifest_sha256': sha(folder / 'evidence-manifest.json'),
                  'reviewed_utc': reviewed}
        review['review_id'] = review_identity(review)
        payload = evidence_payload(report, manifest, signal_id, record, sha(path), review, batch, prior)

        updated = copy.deepcopy(record)
        major, minor, _ = map(int, updated['version'].split('.'))
        updated['version'] = f'{major}.{minor + 1}.0'
        updated['assessment']['disposition'] = 'false_positive'
        updated['assessment']['source_localisation'] = {
            'status': 'contradicted', 'reason': reason, 'evidence': [EVIDENCE]}
        updated['novelty'].update(status='previously_reported', checked_utc=reviewed)
        updated['novelty']['evidence'].append(EVIDENCE)
        updated['novelty']['limits'] = [
            'The eclipses belong to a published eclipsing binary on a neighbouring TIC.',
            'Earlier dated no-match checks remain historical evidence.',
        ]
        updated['evidence'] += [EVIDENCE, prior + '/candidate.json']
        updated['provenance']['runs']['source_attribution'] = manifest['run_id']
        updated['provenance']['source_revisions']['source_attribution'] = manifest['git']['commit']
        # Until a release contains this version it is disclosed, not published.
        publication = updated['publication']
        publication.update(state='disclosed', release_url=None, doi=None,
                           disclosure_url=publication.get('disclosure_url') or record['publication']['release_url'])
        updated['history'].append({
            'date': datetime.now(timezone.utc).date().isoformat(), 'version': updated['version'],
            'change': f'Reviewed pixel source attribution ({reviewed[:10]}, amendment batch {batch}): dips '
                      f'located on published EB TIC {payload["attributed_source"]["tic"]}; disposition '
                      'false_positive, novelty previously_reported. Measurements and first disclosure '
                      f'preserved; version {record["version"]} archived under {prior}.'})
        catalogue.schema_validator().validate(updated)

        # Outside candidates/, so catalogue.records() never sees a half-swapped copy.
        staging = root / '.source-attribution-staging'
        replacement, backup = staging / 'new' / signal_id, staging / 'previous' / signal_id
        if staging.exists():
            raise ValueError('Unfinished amendment requires recovery before retrying')
        replacement.parent.mkdir(parents=True); backup.parent.mkdir()
        old_sources = {f['path']: f['source_sha256'] for f in load(folder / 'evidence-manifest.json')['files']
                       if 'source_sha256' in f}
        try:
            shutil.copytree(folder, replacement)
            shutil.copytree(folder, replacement / prior)
            write(replacement / 'candidate.json', updated)
            write(replacement / EVIDENCE, payload)
            vetting_path = replacement / 'vetting.json'
            if vetting_path.exists():
                vetting = load(vetting_path)
                vetting['scientific_assessment'].update(
                    status='false_positive', planet_probability=None,
                    basis='Reviewed pixel attribution places the dips on a neighbouring published '
                          'eclipsing binary.',
                    review_evidence=[EVIDENCE])
                vetting['open_requirements'] = [r for r in vetting['open_requirements']
                                                if r != 'calibrated_source_attribution']
                vetting['evidence'].append({'path': EVIDENCE, 'sha256': sha(replacement / EVIDENCE)})
                write(vetting_path, vetting)
            text = summary_text(payload)
            novelty = replacement / 'NOVELTY.md'
            novelty.write_text('# Dated source review\n\n' + text +
                               '## Earlier dated checks (superseded current status)\n\n' + novelty.read_text())
            readme = replacement / 'README.md'
            original = readme.read_text()
            split = original.find('\n\n')
            readme.write_text(original[:split] + '\n\n' + text +
                              f'The remaining text is from version {record["version"]}: its measurements stand, '
                              'its classification is superseded above.' + original[split:])
            sources = dict(old_sources)
            sources.update({f'{prior}/{name}': digest for name, digest in old_sources.items()})
            seal(replacement, sources, signal_id)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        row = {'signal_id': signal_id, 'route': ROUTE, 'amends': lock, 'released_version': released_version,
               'previous_version': record['version'], 'version': updated['version'],
               'review_id': review['review_id'], 'attribution_sha256': sha(path),
               'source_run': manifest['run_id'], 'source_revision': manifest['git']['commit'],
               'evidence_sha256': sha(replacement / EVIDENCE), 'prior_dossier': prior,
               'previous_manifest_sha256': review['previous_manifest_sha256'],
               'amended_manifest_sha256': sha(replacement / 'evidence-manifest.json'),
               'scientific_sha256': scientific_digest(replacement, updated['version']),
               'first_public_utc': record['publication']['first_public_utc']}
        outcomes['outcomes'].append(row)
        outcomes.update(date=datetime.now(timezone.utc).date().isoformat(), count=len(outcomes['outcomes']),
                        routes=dict(Counter(r['route'] for r in outcomes['outcomes'])))
        reviews_doc['reviews'].append(review)
        # Keep the previous dossier and ledger bytes until every output is written.
        written = [out / 'outcomes.json', out / 'reviews.json', out / 'README.md',
                   root / 'catalogue.json', root / 'vetting-catalogue.json']
        before = {p: p.read_bytes() if p.exists() else None for p in written}
        created = not out.exists()
        folder.rename(backup)
        try:
            replacement.rename(folder)
            catalogue.validate(load(folder / 'candidate.json'), folder)
            write(out / 'outcomes.json', outcomes)
            write(out / 'reviews.json', reviews_doc)
            (out / 'README.md').write_text(batch_readme(batch, outcomes['outcomes']))
            found = catalogue.records()
            (root / 'catalogue.json').write_bytes(catalogue.index_bytes(found))
            from vetting import refresh
            refresh(found, root)
        except BaseException:
            if folder.exists():
                folder.rename(replacement)
            backup.rename(folder)
            shutil.rmtree(staging)
            for p, data in before.items():
                if data is None:
                    p.unlink(missing_ok=True)
                else:
                    p.write_bytes(data)
            if created and out.exists():
                shutil.rmtree(out)
            found = catalogue.records()
            from vetting import refresh
            refresh(found, root)
            raise
        shutil.rmtree(staging)
        return {**row, 'updated': True}
    finally:
        catalogue.ROOT = previous_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--batch', required=True, help='new amendment batch')
    parser.add_argument('--amends', required=True, help='released batch whose dossier is amended')
    parser.add_argument('--attribution', type=Path, required=True)
    parser.add_argument('--signal-id', required=True)
    args = parser.parse_args()
    print(json.dumps(record_attribution(args.root, args.batch, args.amends, args.attribution, args.signal_id)))


if __name__ == '__main__':
    main()
