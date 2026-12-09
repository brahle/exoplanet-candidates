"""A reviewed nearby-EB attribution becomes a new version without losing earlier records."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import catalogue
import record_source_attribution as r
from export_batch import load, seal, sha, write

SID = 'tic-463186778-s01'


def undo_amendment(folder):
    """Rebuild the pre-review dossier when the repository already carries the amendment."""
    saved_path = folder / 'evidence/source-attribution.json'
    if not saved_path.exists():
        return
    saved = load(saved_path)
    record = load(folder / 'candidate.json')
    record['assessment'] = saved['previous_assessment']
    record['novelty'] = saved['previous_novelty']
    record['evidence'] = [x for x in record['evidence'] if x != 'evidence/source-attribution.json']
    record['provenance']['runs'].pop('source_attribution')
    record['provenance']['source_revisions'].pop('source_attribution')
    record['history'] = record['history'][:-1]
    record['version'] = record['history'][-1]['version']
    write(folder / 'candidate.json', record)
    vetting = load(folder / 'vetting.json')
    vetting['scientific_assessment'].update(status='unclassified', review_evidence=[])
    vetting['open_requirements'].insert(0, 'calibrated_source_attribution')
    vetting['evidence'] = [e for e in vetting['evidence']
                           if e['path'] != 'evidence/source-attribution.json']
    write(folder / 'vetting.json', vetting)
    saved_path.unlink()
    old = load(folder / 'evidence-manifest.json')
    seal(folder, {f['path']: f['source_sha256'] for f in old['files'] if 'source_sha256' in f})


def fixture(base, outcome='located_on_published_eb', private=False):
    root = base / 'repo'; root.mkdir()
    shutil.copytree(ROOT / 'schemas', root / 'schemas')
    folder = root / 'candidates' / SID
    shutil.copytree(ROOT / 'candidates' / SID, folder)
    undo_amendment(folder)
    original = load(folder / 'candidate.json')
    sector = {'sector': 10, 'camera': 3, 'ccd': 2,
              'published_eb': {'centroid_distance_px': 0.1, 'implied_minimum_depth': 0.15},
              'targets': {'463186778': {'centroid_distance_px': 3.6}}}
    report = {
        'pixel_signal_id': 'tic-463186783-s01', 'pixel_ephemeris': {'period_d': 3.63693},
        'signals': {SID: {'source': 'public_dossier', 'candidate_sha256': sha(folder / 'candidate.json'),
                          'evidence_manifest_sha256': sha(folder / 'evidence-manifest.json'),
                          'ephemeris': {'fractional_period_difference': 9e-6,
                                        'epoch_offset_duration': 0.005,
                                        'event_train': {'distinct_events': 29,
                                                        'maximum_abs_residual_duration': 0.13}}}},
        'published_eb': {'record': {'tic': '463186858', 'period_d': 3.636975, 'epoch_bjd': 2458571.7387,
                                    'source_key': 'tess_ten_thousand_new', 'raw_row_number': 7780},
                         'raw_line': '463186858 ...',
                         'extra_fields': {'tmag': 14.18, 'depth_primary_ppt': 50.0}},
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
    return root, folder, source / 'attribution.json', original


class SourceAttribution(unittest.TestCase):
    def test_new_version_records_false_positive_and_preserves_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, folder, path, original = fixture(Path(tmp))
            receipt = r.record_attribution(root, 'phase4-scaled-b003', path, SID)
            new = load(folder / 'candidate.json')
            self.assertTrue(receipt['updated'])
            self.assertEqual(new['assessment']['disposition'], 'false_positive')
            self.assertEqual(new['assessment']['source_localisation']['status'], 'contradicted')
            self.assertEqual(new['novelty']['status'], 'previously_reported')
            self.assertEqual(new['version'], '0.3.0')
            for key in ('signal', 'target', 'host', 'publication'):
                self.assertEqual(new[key], original[key])
            self.assertEqual(new['history'][:-1], original['history'])
            saved = load(folder / 'evidence/source-attribution.json')
            self.assertEqual(saved['previous_assessment'], original['assessment'])
            self.assertEqual(saved['previous_novelty'], original['novelty'])
            vetting = load(folder / 'vetting.json')
            self.assertEqual(vetting['scientific_assessment']['status'], 'false_positive')
            previous = catalogue.ROOT
            try:
                catalogue.ROOT = root
                catalogue.validate(new, folder)
            finally:
                catalogue.ROOT = previous
            # Identical repeat is a no-op.
            before = sha(folder / 'evidence-manifest.json')
            self.assertFalse(r.record_attribution(root, 'phase4-scaled-b003', path, SID)['updated'])
            self.assertEqual(sha(folder / 'evidence-manifest.json'), before)

    def test_unlocated_or_changed_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, folder, path, _ = fixture(Path(tmp), outcome='unresolved')
            with self.assertRaises(ValueError):
                r.record_attribution(root, 'phase4-scaled-b003', path, SID)
        with tempfile.TemporaryDirectory() as tmp:
            root, folder, path, _ = fixture(Path(tmp))
            (folder / 'NOVELTY.md').write_text('changed\n')
            record = load(folder / 'candidate.json'); record['title'] += ' '
            write(folder / 'candidate.json', record)
            with self.assertRaises(ValueError):
                r.record_attribution(root, 'phase4-scaled-b003', path, SID)
        with tempfile.TemporaryDirectory() as tmp:
            root, folder, path, _ = fixture(Path(tmp))
            path.write_text(path.read_text().replace('29', '30'))
            with self.assertRaises(ValueError):
                r.record_attribution(root, 'phase4-scaled-b003', path, SID)

    def test_private_paths_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, path, _ = fixture(Path(tmp), private=True)
            with self.assertRaises(ValueError):
                r.record_attribution(root, 'phase4-scaled-b003', path, SID)


if __name__ == '__main__':
    unittest.main()
