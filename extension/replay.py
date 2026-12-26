"""Validate or rebuild the atlas and all measurements from signed-off row scores."""
import argparse
if not __debug__:
    raise RuntimeError('Replay requires normal Python assertions')
import csv
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path
from random import Random

from extension.suite import cases, design, variants
from extension.run_models import PINS

HOME = Path(__file__).resolve().parent
NAMES = list(PINS)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def freeze():
    lock = json.loads((HOME / 'FREEZE.json').read_bytes())
    for name, sha in lock.items():
        if name == 'review.json':
            data = json.dumps([r for r, _ in design()], separators=(',', ':')).encode()
        else:
            data = (HOME / name).read_bytes().replace(b'\r\n', b'\n')
        # The original Windows package marker alone used CRLF at freeze time.
        if name == '__init__.py':
            data = data.replace(b'\n', b'\r\n')
        if digest(data) != sha:
            raise ValueError('Changed design: ' + name)
    return lock


def ingest(folder):
    lock = freeze()
    rows = list(design())
    logs, meta = {}, {}
    for name, pin in PINS.items():
        path = folder / f'review-{name}.jsonl'
        records = [json.loads(line) for line in path.read_bytes().splitlines()]
        h = records.pop(0)['meta']
        if ((h['model'], h['revision']) != pin or h['source'] != lock['review.json']
                or h['script'] != lock['run_models.py'] or h['batch'] != 16):
            raise ValueError('Unexpected settings: ' + name)
        meta[name] = h
        logs[name] = {}
        for (r, expected), actual in zip(rows, records, strict=True):
            if (actual['id'] != r['id'] or actual['seed'] != 0
                    or actual['prompt_sha'] != digest(r['text'].encode())):
                raise ValueError('Unmatched prompt ' + r['id'])
            logs[name][actual['id']] = [actual['no'], actual['yes']]
    with (HOME / 'scores.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['case'] + [n+'_'+s for n in NAMES for s in ['no', 'yes']])
        for record, _ in rows:
            k = record['id']
            w.writerow([k] + [v for n in NAMES for v in logs[n][k]])
    (HOME / 'models.json').write_text(json.dumps(meta, indent=2)+'\n', encoding='utf8')


# File checksums bind the exact observations to this replay after inference.
CHECKS = {
    "scores.csv": "0ad76c0aa1dc95830bd3a8c730ed05803b539edb8a1d04cec15b7434f6a5c62a",
    "models.json": "d1f0c35fcf0f916bcfe3c75a92af3e74b18b411001a4db6f721d905dbc77eea1",
    "FREEZE.json": "f96553f411aa53c9729605eda270d24fe66f0ddfb243d6b1e5013f84907026d3"
}
TOKENS = {'smol17': [[4607], [10407]], 'qwen15': [[2152], [9693]], 'qwen3': [[2152], [9693]], 'phi35': [[694], [4874]], 'mistral7': [[1476], [5849]], 'qwen7': [[2152], [9693]]}


def verify_meta(manifest,lock):
    if set(manifest)!=set(PINS):
        raise ValueError('Unexpected checkpoints')
    for name,row in manifest.items():
        settings = dict(model=PINS[name][0],revision=PINS[name][1],batch=16,
                        source=lock['review.json'],script=lock['run_models.py'],
                        precision='nf4' if name in ('qwen7','mistral7') else 'bf16',
                        classes=TOKENS[name])
        for key,value in settings.items():
            if row.get(key)!=value:
                raise ValueError('Unexpected '+key+' for '+name)


def read():
    lock=freeze()
    verify_meta(json.loads((HOME/'models.json').read_bytes()),lock)
    for filename,sha in CHECKS.items():
        if digest((HOME/filename).read_bytes().replace(b'\r\n',b'\n'))!=sha:
            raise ValueError('Checksum mismatch in '+filename)
    return parse_scores(HOME/'scores.csv')


def parse_scores(path):
    with path.open(encoding='utf8') as f:
        reader = csv.reader(f)
        expected = ['case'] + [n+'_'+s for n in NAMES for s in ['no', 'yes']]
        if next(reader) != expected:
            raise ValueError('Wrong column order')
        out = {}
        for (r, _), row in zip(design(), reader, strict=True):
            if row[0] != r['id'] or row[0] in out or len(row) != len(expected):
                raise ValueError('Wrong row ' + row[0])
            out[row[0]] = {}
            for i, n in enumerate(NAMES):
                no, yes = map(float, row[2*i+1:2*i+3])
                if not math.isfinite(no) or not math.isfinite(yes):
                    raise ValueError('Non-finite score')
                out[row[0]][n] = -1 if no == yes else int(yes > no)
    return out


def compute(predictions):
    data = list(cases())
    for c in data:
        c['pred'] = {n: [predictions[c['id']+'-'+v][n] for v in ('base', 'reverse')] for n in NAMES}
    report = {'base_cases':len(data),'topics':64, 'models':{},
              'always_no':sum(1-c['answer'] for c in data),
              'missing_only':sum(int(not c['complete']) == c['answer'] for c in data)}
    for n in NAMES:
        cnt = Counter({k:0 for k in ['base','reverse','joint','corrections','regressions','switches',
                                    'ties','tone_flips','policy_correct','policy_cases','false_changes',
                                    'invariant_cases','tone_ties','policy_ties']})
        topics = {}
        for c in data:
            a, b = c['pred'][n]
            y = c['answer']
            cnt['base'] += a == y
            cnt['reverse'] += b == y
            cnt['joint'] += a == b == y
            stats = topics.setdefault(c['topic'],[0,0])
            stats[0] += int(a == b == y)
            stats[1] += int(b == y) - int(a == y)
            if -1 in (a,b):
                cnt['ties'] += 1
            elif a != b:
                cnt['switches'] += 1
                cnt['corrections' if b == y else 'regressions'] += 1
            for view,d in variants(c):
                if view not in ('tone','policy'):
                    continue
                x = predictions[c['id']+'-'+view][n]
                valid = -1 not in (a,x)
                cnt[view+'_ties'] += not valid
                if view=='tone':
                    cnt['tone_flips'] += valid and a != x
                elif d['answer'] != y:
                    cnt['policy_cases'] += 1
                    cnt['policy_correct'] += a == y and x == d['answer']
                else:
                    cnt['invariant_cases'] += 1
                    cnt['false_changes'] += valid and a != x
        assert cnt['switches']==cnt['corrections']+cnt['regressions']
        assert cnt['policy_cases'] + cnt['invariant_cases']==128
        rng = Random(4129)
        units = list(topics.values())
        samples=[list(map(sum,zip(*rng.choices(units,k=len(units))))) for _ in range(5000)]
        result=dict(cnt)
        for i,key in enumerate(('joint_percent','shift_pp')):
            values=sorted(100*s[i]/len(data) for s in samples)
            result[key]=[round(x,3) for x in (values[125],sum(s[i] for s in units)*100/len(data),values[4874])]
        report['models'][n]=result
    return report,dict(models=NAMES,cases=data)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--ingest', type=Path)
    args=ap.parse_args()
    if args.ingest:
        ingest(args.ingest)
    report, data = compute(read())
    outputs={HOME/'summary.json': json.dumps(report,indent=2)+'\n',
             HOME.parent/'atlas/results.js': 'window.RESULTS = '+json.dumps(data, separators=(',',':'))+';\n'}
    for path,text in outputs.items():
        if args.ingest:
            path.write_bytes(text.encode())
        elif path.read_text('utf8')!=text:
            raise ValueError('Mismatch in '+path.name)
    print('Verified',len(data['cases']),'cases and',len(data['models']),'checkpoints')
    for name,x in report['models'].items():
        print(name,*(x[k] for k in ('base','reverse','joint','switches','ties','policy_correct','policy_cases')))
if __name__=='__main__':
    main()
