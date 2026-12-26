import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from extension import replay
from extension.by_answer import breakdown


class ReplayTests(unittest.TestCase):
    def test_wrong_manifest(self):
        for k in ['precision','source','revision','script','batch','classes','model']:
            manifest=json.loads((replay.HOME/'models.json').read_bytes())
            manifest['phi35'][k]=None
            with self.assertRaisesRegex(ValueError,k):
                replay.verify_meta(manifest,replay.freeze())

    def test_bad_scores(self):
        rows=(replay.HOME/'scores.csv').read_text().splitlines()
        with TemporaryDirectory() as td:
            file=Path(td)/'bad.csv'
            for bad in (rows[2],rows[1].split(',')[0]+',nan,'+rows[1].split(',',2)[2],
                        rows[1]+',0', rows[1].replace('-base','-reverse')):
                file.write_text('\n'.join([rows[0],bad,*rows[2:]]))
                with self.assertRaises(ValueError):
                    replay.parse_scores(file)

    def test_accounting(self):
        import csv
        report,_=replay.compute(replay.read())
        for line in csv.DictReader(breakdown().splitlines()):
            k=line['reader']
            self.assertEqual(int(line['yes_total']),144)
            self.assertEqual(int(line['no_total']),368)
            self.assertEqual(int(line['joint']),int(line['yes_both'])+int(line['no_both']))
            if k in replay.NAMES:
                self.assertEqual(int(line['joint']),report['models'][k]['joint'])
        self.assertEqual(report['missing_only'],400)
        self.assertEqual(report['always_no'],368)
