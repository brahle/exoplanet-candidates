"""A reviewed nearby-EB attribution becomes a releasable amendment batch; released ledgers stay fixed."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import batch_release as release
import catalogue
import record_source_attribution as r
from export_batch import load, seal, sha, write

SID = 'tic-464547401-s01'  # declared validation fixture, so packaged inspections can run this test
RELEASED = 'fixture-released'
AMEND = 'fixture-attribution'
TAG = 'fixture-released-v0.1.0'
OLD_URL = 'https://github.com/fixture/repo/releases/tag/' + TAG


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root, text=True).strip()


def review_id(review):
    body = {k: v for k, v in review.items() if k not in {'review_id', 'reviewed_utc'}}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def fixture(base, outcome='located_on_published_eb', private=False):
    root = base / 'repo'; root.mkdir()
    shutil.copytree(ROOT / 'schemas', root / 'schemas')
    folder = root / 'candidates' / SID
    shutil.copytree(ROOT / 'candidates' / SID, folder)
    record = load(folder / 'candidate.json')
    record['publication'].update(state='published', release_url=OLD_URL)
    write(folder / 'candidate.json', record)
    receipt = load(folder / 'publication-receipt.json')
    receipt.update(release_url=OLD_URL, locked_dossier_version=record['version'])
    write(folder / 'publication-receipt.json', receipt)
    seal(folder, {f['path']: f['source_sha256'] for f in load(folder / 'evidence-manifest.json')['files']
                  if 'source_sha256' in f})
    released = root / 'batches' / RELEASED
    review = {'signal_id': SID, 'assessment_sha256': 'b' * 64, 'publication_tier': 'evidence_inspection',
              'disposition': record['assessment']['disposition']}
    review['review_id'] = review_id(review)
    write(released / 'reviews.json', {'report_sha256': 'a' * 64, 'reviews': [review]})
    write(released / 'outcomes.json', {'count': 1, 'routes': {'provisional_signal_record': 1},
          'report_sha256': 'a' * 64, 'outcomes': [{'signal_id': SID, 'route': 'provisional_signal_record',
                                                   'assessment_sha256': 'b' * 64}]})
    write(released / 'release-manifest.json', {
        'batch': RELEASED, 'release_tag': TAG, 'records': [{'id': SID, 'version': record['version']}],
        'review_document_sha256': sha(released / 'reviews.json'),
        'outcomes_sha256': sha(released / 'outcomes.json')})
    write(root / 'catalogue.json', json.loads(catalogue.index_bytes(release.validate_records(root, False))))
    sector = {'sector': 10, 'camera': 3, 'ccd': 2,
              'published_eb': {'centroid_distance_px': 0.1, 'implied_minimum_depth': 0.15},
              'targets': {SID.split('-')[1]: {'centroid_distance_px': 3.6}}}
    report = {
        'pixel_signal_id': SID, 'pixel_ephemeris': {'period_d': 3.6},
        'signals': {SID: {'source': 'public_dossier', 'candidate_sha256': sha(folder / 'candidate.json'),
                          'evidence_manifest_sha256': sha(folder / 'evidence-manifest.json'),
                          'ephemeris': {'fractional_period_difference': 9e-6,
                                        'epoch_offset_duration': 0.005,
                                        'event_train': {'distinct_events': 29,
                                                        'maximum_abs_residual_duration': 0.13}}}},
        'published_eb': {'record': {'tic': '999', 'period_d': 3.6, 'epoch_bjd': 2458571.7,
                                    'source_key': 'tess_ten_thousand_new', 'raw_row_number': 1},
                         'raw_line': '999 ...', 'extra_fields': {'tmag': 14.18, 'depth_primary_ppt': 50.0}},
        'sectors': [sector, dict(sector, sector=37)],
        'verdict': {'agreeing_sectors': [10, 37], 'signals': {SID: outcome}},
        'limits': ['PRF systematics uncalibrated'],
    }
    if private:
        report['limits'].append('see /home/someone/run')
    source = base / 'run'; source.mkdir()
    write(source / 'attribution.json', report)
    write(source / 'manifest.json', {
        'command': 'vet-eb-pixel-attribution', 'run_id': 'fixture-run', 'ok': True,
        'finished_utc': '2026-12-09T11:42:16.000000Z', 'git': {'commit': 'c' * 40},
        'outputs': {'attribution.json': sha(source / 'attribution.json')}})
    return root, folder, source / 'attribution.json'


def commit(root, message='Fixture only'):
    if not (root / '.git').exists():
        git(root, 'init', '-q', '-b', 'main'); git(root, 'config', 'user.name', 'Fixture')
        git(root, 'config', 'user.email', 'fixture@example.invalid')
    git(root, 'add', '-A'); git(root, 'commit', '-qm', message)
    return git(root, 'rev-parse', 'HEAD')


def tamper(root, folder, change):
    record = load(folder / 'candidate.json'); change(record)
    write(folder / 'candidate.json', record)
    seal(folder, {f['path']: f['source_sha256'] for f in load(folder / 'evidence-manifest.json')['files']
                  if 'source_sha256' in f})
    write(root / 'catalogue.json', json.loads(catalogue.index_bytes(release.validate_records(root, False))))


def package_tools(root):
    for name in ('pyproject.toml', 'uv.lock'):
        shutil.copy(ROOT / name, root / name)
    shutil.copytree(ROOT / 'scripts', root / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
    write(root / 'tests/fixture-dossiers.json', {'schema_version': 1, 'dossier_ids': [SID]})
    (root / 'tests/test_placeholder.py').write_text('')


def ledger_hashes(root):
    return {p.name: sha(p) for p in sorted((root / 'batches' / RELEASED).iterdir())}


class SourceAttribution(unittest.TestCase):
    def stage(self, base, **kwargs):
        root, folder, path = fixture(base, **kwargs)
        original_bytes = {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob('*') if p.is_file()}
        locked = ledger_hashes(root)
        receipt = r.record_attribution(root, AMEND, RELEASED, path, SID)
        return root, folder, path, original_bytes, locked, receipt

    def test_review_mismatch_is_resolved_by_a_new_bound_amendment_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, folder, path, _, locked, receipt = self.stage(base)
            self.assertTrue(receipt['updated'])
            self.assertEqual(ledger_hashes(root), locked)
            with self.assertRaisesRegex(ValueError, 'Record, review and release tier disagree'):
                release.batch_records(root, RELEASED)
            records, _, amend = release.batch_records(root, AMEND)
            self.assertEqual([x['assessment']['disposition'] for x in records], ['false_positive'])
            review = load(amend / 'reviews.json')['reviews'][0]
            self.assertEqual(review['previous_disposition'], 'unclassified_transit_like_signal')
            self.assertEqual(load(folder / r.EVIDENCE)['review'], review)
            commit(root)
            manifest = release.prepare(root, AMEND, AMEND + '-v0.1.0', base / 'assets',
                                       package_format='whole-repository-v1')
            self.assertEqual(manifest['review_document_sha256'], sha(amend / 'reviews.json'))
            self.assertEqual(manifest['records'][0]['disposition'], 'false_positive')
            extracted = base / 'extracted'; extracted.mkdir()
            release.inspect_archive(base / 'assets' / (AMEND + '-v0.1.0-evidence.tar.gz'), manifest,
                                    manifest['asset']['sha256'], extracted)
            self.assertFalse(r.record_attribution(root, AMEND, RELEASED, path, SID)['updated'])

    def test_unreleased_amendment_claims_no_release_and_archives_prior_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, folder, _, original, _, receipt = self.stage(Path(tmp))
            old = json.loads(original['candidate.json'])
            new = load(folder / 'candidate.json')
            self.assertEqual(new['publication']['state'], 'disclosed')
            self.assertIsNone(new['publication']['release_url'])
            self.assertEqual(new['publication']['first_public_utc'], old['publication']['first_public_utc'])
            self.assertEqual(new['version'], receipt['version'])
            for key in ('signal', 'target'):
                self.assertEqual(new[key], old[key])
            self.assertEqual(new['history'][:-1], old['history'])
            prior = folder / receipt['prior_dossier']
            self.assertEqual({p.relative_to(prior).as_posix(): p.read_bytes() for p in prior.rglob('*') if p.is_file()},
                             original)
            saved = load(folder / r.EVIDENCE)
            self.assertEqual(saved['previous_assessment'], old['assessment'])
            self.assertEqual(load(folder / 'vetting.json')['scientific_assessment']['status'], 'false_positive')
            previous = catalogue.ROOT
            try:
                catalogue.ROOT = root
                catalogue.validate(new, folder)
            finally:
                catalogue.ROOT = previous

    def test_sealed_text_stays_true_through_disclosure_and_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, folder, _, _, _, _ = self.stage(base)
            saved = load(folder / r.EVIDENCE)
            self.assertNotIn('release', saved)
            text = ' '.join(p.read_text() for p in [folder / r.EVIDENCE, folder / 'README.md', folder / 'NOVELTY.md',
                                                    root / 'batches' / AMEND / 'README.md'])
            for claim in ('Staged', 'locally', 'pending', 'authoriz', 'awaits'):
                self.assertNotIn(claim, text)
            sealed = sha(folder / r.EVIDENCE)
            pushed = commit(root)

            def disclosure_fetch(url, path):
                write(path, {'commit': {'sha': pushed}} if '/branches/' in url else
                      {'private': False, 'default_branch': 'main', 'pushed_at': '2026-12-11T01:00:00Z'})
                return path
            with patch.object(release, 'fetch', disclosure_fetch):
                self.assertEqual(release.record_disclosure(root, AMEND, 'fixture/repo', pushed, 'none')['updated_records'], 1)
                self.assertEqual(release.record_disclosure(root, AMEND, 'fixture/repo', pushed, 'none')['updated_records'], 0)
            self.assertEqual(load(root / 'batches' / AMEND / 'publication-receipt.json')['disclosure_kind'], 'amended_versions')
            commit(root, 'Disclosure receipt')
            tag = AMEND + '-v0.1.0'
            manifest = release.prepare(root, AMEND, tag, base / 'assets', package_format='whole-repository-v1')
            url = 'https://github.com/fixture/repo/releases/tag/' + tag
            metadata = {'draft': False, 'immutable': True, 'published_at': '2026-12-11T02:00:00Z',
                        'html_url': url, 'target_commitish': manifest['source_commit'], 'id': 2}
            cert = base / 'certificate.json'
            write(cert, {'status': 'passed', 'verification_kind': 'public_evidence_inspection', 'release_url': url,
                         'source_commit': manifest['source_commit'], 'archive_sha256': manifest['asset']['sha256']})

            def release_fetch(address, path):
                write(path, manifest if address.endswith('/release-manifest.json') else metadata)
                return path
            with patch.object(release, 'fetch', release_fetch):
                self.assertEqual(release.record_release(root, AMEND, 'fixture/repo', tag, cert)['updated_records'], 1)
                self.assertEqual(release.record_release(root, AMEND, 'fixture/repo', tag, cert)['updated_records'], 0)
            record = load(folder / 'candidate.json')
            self.assertEqual((record['publication']['state'], record['publication']['release_url']), ('published', url))
            receipt = load(folder / 'publication-receipt.json')
            self.assertEqual(receipt['previous_releases'][0]['release_url'], OLD_URL)
            self.assertEqual(sha(folder / r.EVIDENCE), sealed)
            release.batch_records(root, AMEND)

    def test_released_ledgers_cannot_be_mutated(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, folder, path = fixture(base)
            locked = ledger_hashes(root)
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                r.record_attribution(root, RELEASED, RELEASED, path, SID)
            with self.assertRaisesRegex(ValueError, 'ledgers are immutable'):
                r.record_attribution(root, RELEASED, 'another-release', path, SID)
            (root / 'batches/other').mkdir()
            write(root / 'batches/other/outcomes.json', {'count': 0, 'routes': {}, 'outcomes': []})
            with self.assertRaisesRegex(ValueError, 'own amendment batch'):
                r.record_attribution(root, 'other', RELEASED, path, SID)
            shutil.rmtree(root / 'batches/other')
            self.assertEqual(ledger_hashes(root), locked)
            self.assertEqual(load(folder / 'candidate.json')['assessment']['disposition'], 'unclassified_transit_like_signal')
            r.record_attribution(root, AMEND, RELEASED, path, SID)
            commit(root)
            with self.assertRaisesRegex(ValueError, 'already has an immutable release'):
                release.prepare(root, RELEASED, 'fixture-released-v0.2.0', base / 'assets')
            url = 'https://github.com/fixture/repo/releases/tag/fixture-released-v0.2.0'
            other = dict(load(root / 'batches' / RELEASED / 'release-manifest.json'), release_tag='fixture-released-v0.2.0')
            with patch.object(release, 'batch_records', return_value=([], 0, root / 'batches' / RELEASED)), \
                    patch.object(release, 'fetch', lambda a, p: (write(p, other if a.endswith('manifest.json') else {
                        'draft': False, 'immutable': True, 'published_at': '2026-12-11T00:00:00Z', 'html_url': url,
                        'target_commitish': None}), p)[1]):
                cert = base / 'cert.json'
                write(cert, {'status': 'passed', 'verification_kind': 'public_evidence_inspection', 'release_url': url,
                             'source_commit': None, 'archive_sha256': None})
                other.update(records=[], source_commit=None, asset={'sha256': None})
                with self.assertRaisesRegex(ValueError, 'ledger is immutable'):
                    release.record_release(root, RELEASED, 'fixture/repo', 'fixture-released-v0.2.0', cert)
            reviews = root / 'batches' / RELEASED / 'reviews.json'
            reviews.write_text(reviews.read_text().replace('evidence_inspection', 'false_positive'))
            with self.assertRaisesRegex(ValueError, 'changed after its immutable release'):
                release.batch_records(root, AMEND)

    def test_science_or_first_disclosure_cannot_drift_after_staging(self):
        changes = [lambda x: x['signal']['period_d'].update(value=9.0),
                   lambda x: x['publication'].update(first_public_utc='2020-01-01T00:00:00Z')]
        for change in changes:
            with tempfile.TemporaryDirectory() as tmp:
                root, folder, *_ = self.stage(Path(tmp))
                tamper(root, folder, change)
                with self.assertRaisesRegex(ValueError, 'differs from its amendment ledger'):
                    release.batch_records(root, AMEND)

    def test_batch_evidence_package_binds_amendment_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, folder, *_ = self.stage(base)
            package_tools(root)
            commit(root)
            manifest = release.prepare(root, AMEND, AMEND + '-v0.1.0', base / 'assets')
            self.assertEqual(manifest['package_format'], 'batch-evidence-v2')
            extracted = base / 'extracted'; extracted.mkdir()
            packaged, _ = release.inspect_archive(base / 'assets' / (AMEND + '-v0.1.0-evidence.tar.gz'),
                                                  manifest, manifest['asset']['sha256'], extracted)
            self.assertFalse((packaged / 'batches' / RELEASED / 'release-manifest.json').exists())
            tamper(root, folder, lambda x: x['signal']['period_d'].update(value=9.0))
            commit(root, 'Drift')
            with self.assertRaisesRegex(ValueError, 'differs from its amendment ledger'):
                release.prepare(root, AMEND, AMEND + '-v0.1.1', base / 'assets2')

    def test_interrupted_staging_restores_dossier_and_ledgers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, folder, path = fixture(Path(tmp))
            before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            import vetting
            real = vetting.refresh
            calls = []

            def failing(*args, **kwargs):
                calls.append(1)
                if len(calls) == 1:
                    raise OSError('injected')
                return real(*args, **kwargs)
            with patch.object(vetting, 'refresh', failing), self.assertRaises(OSError):
                r.record_attribution(root, AMEND, RELEASED, path, SID)
            after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()
                     and not p.relative_to(root).as_posix().startswith('browse/') and p.name != 'vetting-catalogue.json'}
            self.assertEqual(after, {k: v for k, v in before.items() if k in after or not k.startswith('browse/')})
            self.assertFalse((root / 'batches' / AMEND).exists())
            self.assertEqual(sorted(p.name for p in folder.parent.iterdir()), [SID])
            self.assertTrue(r.record_attribution(root, AMEND, RELEASED, path, SID)['updated'])
            (root / '.source-attribution-staging').mkdir()
            with self.assertRaisesRegex(ValueError, 'Unfinished amendment'):
                r.record_attribution(root, AMEND, RELEASED, path, SID)

    def test_unlocated_changed_or_private_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, path = fixture(Path(tmp), outcome='unresolved')
            with self.assertRaises(ValueError):
                r.record_attribution(root, AMEND, RELEASED, path, SID)
        with tempfile.TemporaryDirectory() as tmp:
            root, folder, path = fixture(Path(tmp))
            record = load(folder / 'candidate.json'); record['title'] += ' '
            write(folder / 'candidate.json', record)
            with self.assertRaises(ValueError):
                r.record_attribution(root, AMEND, RELEASED, path, SID)
        with tempfile.TemporaryDirectory() as tmp:
            root, _, path = fixture(Path(tmp))
            path.write_text(path.read_text().replace('29', '30'))
            with self.assertRaises(ValueError):
                r.record_attribution(root, AMEND, RELEASED, path, SID)
        with tempfile.TemporaryDirectory() as tmp:
            root, _, path = fixture(Path(tmp), private=True)
            with self.assertRaises(ValueError):
                r.record_attribution(root, AMEND, RELEASED, path, SID)
            self.assertFalse((root / 'batches' / AMEND).exists())

    def test_repository_amendment_batches_are_bound_and_claim_only_their_release(self):
        for outcomes in sorted((ROOT / 'batches').glob('*/outcomes.json')):
            ledger = load(outcomes)
            if ledger.get('format') != r.FORMAT:
                continue
            folder = outcomes.parent
            records, _, _ = release.batch_records(ROOT, folder.name)
            tag = load(folder / 'release-manifest.json')['release_tag'] if (folder / 'release-manifest.json').exists() else None
            for record in records:
                url = record['publication']['release_url']
                self.assertTrue(url is None or (tag and url.endswith('/' + tag)), record['id'])
                self.assertNotIn('release', load(ROOT / 'candidates' / record['id'] / r.EVIDENCE))


if __name__ == '__main__':
    unittest.main()
