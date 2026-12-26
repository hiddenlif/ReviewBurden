"""Post hoc decomposition of joint success by the required action."""
import argparse
from collections import Counter
import csv
from io import StringIO
from extension.replay import HOME, read, NAMES
from extension.suite import cases


def breakdown():
    rows = list(cases())
    decisions = read()
    counts = Counter(c['answer'] for c in rows)
    out = StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['reader','yes_both','yes_total','no_both','no_total','joint','balanced_percent'])
    for n in NAMES + ['always_no','missing_only','policy_check']:
        right = Counter()
        for c in rows:
            k = c['answer']
            if n in NAMES:
                hit = all(decisions[c['id']+'-'+v][n]==k for v in ('base','reverse'))
            elif n == 'policy_check':
                required = (c['rule'] in ('always','unless') or c['claim'])
                waived = c['rule'] in ('unless','both') and c['exempt']
                hit = int(required and not waived and not c['complete']) == k
            else:
                hit = int(n=='missing_only' and not c['complete']) == k
            right[k] += hit
        balanced = 50 * sum(right[k]/counts[k] for k in (1,0))
        writer.writerow([n,right[1],counts[1],right[0],counts[0],sum(right.values()),f'{balanced:.2f}'])
    return out.getvalue()


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true')
    path=HOME/'by_answer.csv'
    text=breakdown()
    if ap.parse_args().write:
        path.write_bytes(text.encode())
    if path.read_text('utf8')!=text:
        raise ValueError('Changed class counts')
    print(text,end='')
