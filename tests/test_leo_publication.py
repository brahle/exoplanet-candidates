"""Unknown fixed-hypothesis errors and final-LEO ledgers must stay explicit."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

from jsonschema import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import catalogue
import export_leo_batch as leo
from export_batch import load, sha, write


class LeoPublication(unittest.TestCase):
    def test_wrong_figures_and_missing_complete_pass_packet_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            image = Path(temporary) / 'binding-fixture'; image.write_bytes(b'sealed byte fixture')
            ep = dict(period_d=3.,epoch_bjd_tdb=2457001.,duration_h=2.)
            packet = dict(signal_id='tic-1-s01',development=False,final_packet=True,
                leo=dict(signal_id='tic-1-s01',outcome='complete_pass',batch='phase4-scaled-b007'),
                diagnostic_ephemeris=ep,figure_manifest=dict(ephemeris=copy.deepcopy(ep),images={k:sha(image) for k in leo.VIEWS}))
            bundle = dict(format=leo.FORMAT,batch='phase4-scaled-b007',count=1,
                rows=[dict(signal_id='tic-1-s01',batch='phase4-scaled-b007',outcome='complete_pass')],
                packets=[dict(packet=packet,images={k:dict(path=str(image),sha256=sha(image)) for k in leo.VIEWS})])
            self.assertEqual(leo.check_bundle(bundle),{'tic-1-s01'})
            wrong = copy.deepcopy(bundle);wrong['packets'][0]['packet']['diagnostic_ephemeris']['period_d']=6.
            with self.assertRaisesRegex(ValueError,'another ephemeris'):leo.check_bundle(wrong)
            missing = copy.deepcopy(bundle);missing['packets']=[]
            with self.assertRaisesRegex(ValueError,'Every complete pass'):leo.check_bundle(missing)
            image.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Figure bytes'):leo.check_bundle(bundle)

    def record(self):
        record = load(ROOT / 'candidates/tic-464547401-s01/candidate.json')
        record['schema_version'] = '1.4'
        record['signal']['period_d']['error'] = None
        record['signal']['epoch_btjd']['error'] = None
        record['signal']['covariance_epoch_period_d2'] = None
        record['signal']['covariance_method'] = leo.UNKNOWN_COVARIANCE
        record['signal']['limits'].append('Ephemeris uncertainty unavailable for this fixed hypothesis.')
        return record

    def test_nullable_ephemeris_contract_is_new_paired_and_unclassified_only(self):
        record = self.record(); validator = catalogue.schema_validator()
        validator.validate(record)
        for version in ['1.0','1.1','1.2','1.3']:
            broken = copy.deepcopy(record); broken['schema_version'] = version
            with self.assertRaises(ValidationError): validator.validate(broken)
        for field in ['period_d','epoch_btjd']:
            broken = copy.deepcopy(record); broken['signal'][field]['error'] = 0.01
            with self.assertRaises(ValidationError): validator.validate(broken)
        broken = copy.deepcopy(record); broken['signal']['covariance_epoch_period_d2'] = [[1.,0.],[0.,1.]]
        with self.assertRaises(ValidationError): validator.validate(broken)
        for mutate in [lambda r:r['assessment'].update(disposition='planet_candidate'),
                       lambda r:r['signal'].update(limits=['Unrelated limit']),
                       lambda r:r['signal'].update(covariance_method='Zero error assumed')]:
            broken = copy.deepcopy(record); mutate(broken)
            with self.assertRaises(ValidationError): validator.validate(broken)

    def test_private_paths_in_error_text_are_removed_but_failures_retained(self):
        value = dict(error='Failed to acquire /home/operator/cache/star.fits: budget exhausted',
                     outcome='flux_pass_pixel_incomplete', metrics=dict(offset_qual=3.2))
        public = leo.public_science(value)
        self.assertNotIn('/home/', json.dumps(public))
        self.assertIn('budget exhausted', public['error'])
        self.assertEqual(public['metrics'], value['metrics'])
        leo.safe_public(public)

    def test_ledger_omissions_and_nonpass_promotions_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); folder = root / 'batches/phase4-scaled-b007';folder.mkdir(parents=True)
            report = dict(rows=[dict(signal_id='tic-1-s01', outcome='complete_pass'),dict(signal_id='tic-2-s01', outcome='fail')])
            write(folder / 'report.json', report)
            outcomes = dict(batch=folder.name,count=2,report_sha256=sha(folder / 'report.json'),
                routes=dict(provisional_signal_record=1,ledger_only=1),outcomes=[
                    dict(signal_id='tic-1-s01',route='provisional_signal_record',leo_outcome='complete_pass'),
                    dict(signal_id='tic-2-s01',route='ledger_only',leo_outcome='fail')])
            write(folder / 'reviews.json',dict(report_sha256=outcomes['report_sha256'],records=[]))
            with self.assertRaisesRegex(ValueError,'review/selection'):leo.release_records(root,folder,outcomes,{})
            outcomes['outcomes'][1]['route']='provisional_signal_record';outcomes['routes']={'provisional_signal_record':2}
            with self.assertRaisesRegex(ValueError,'complete pass only'):leo.release_records(root,folder,outcomes,{})
            outcomes['count']=3
            with self.assertRaisesRegex(ValueError,'conservation'):leo.release_records(root,folder,outcomes,{})
