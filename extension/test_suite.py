import unittest
from collections import Counter
from extension.suite import cases,design,variants

class DesignTests(unittest.TestCase):
    def test_grid(self):
        cs=list(cases())
        self.assertEqual(len(cs),512)
        self.assertEqual(len(set(d['topic'] for d in cs)),64)
        self.assertEqual(set(Counter((c['rule'],c['claim'],c['complete'],c['exempt'],c['review']) for c in cs).values()),{8})
        rows=list(design())
        self.assertEqual(len(rows),1280)
        self.assertEqual(len({r['text'] for r,_ in rows}),1280)
        self.assertEqual(len({r['id'] for r,_ in rows}),1280)
        self.assertEqual(sum(d['answer'] for d in cs),144)

    def test_independent_readback(self):
        for stimulus,label in design():
            lines=stimulus['text'].splitlines()
            paper=next(v for v in lines if v.startswith('Paper:'))
            policy=next(v for v in lines if v.startswith('Journal:'))
            has_claim='claim superiority.' in paper
            waiver='exemption is on file.' in paper
            missing='omits the comparison.' in paper
            requires=True
            if 'superiority' in policy and not has_claim:
                requires=False
            if 'documented exemption' in policy and waiver:
                requires=False
            self.assertEqual(label,int(missing and requires),stimulus)

    def test_pairing(self):
        for c in cases():
            v=dict(variants(c))
            self.assertEqual(v['reverse'],c)
            if 'tone' in v:
                self.assertEqual(set(k for k in c if c[k]!=v['tone'][k]),{'review'})
                self.assertEqual(v['policy']['paper'],c['paper'])
                self.assertNotEqual(v['policy']['policy'],c['policy'])
