"""A prospective, synthetic transfer check for the decision to request work."""
from itertools import product
import hashlib
import json
from pathlib import Path

TOPICS = """indexing maps
sorting postcards
packing parcels
checking captions
filing invoices
routing buses
restoring photos
transcribing music
labeling luggage
counting tickets
formatting footnotes
shelving books
scheduling lectures
rendering subtitles
drawing contour lines
locating chess pieces
laying tiles
reading street signs
matching receipts
grouping recipes
scanning sheet music
numbering seats
assembling puzzles
tracing rivers
timing relay races
cutting fabric
folding cartons
balancing stage lights
recording rain totals
predicting elevator waits
cataloguing prints
placing waypoints
classifying typefaces
ordering queue numbers
locating empty shelves
counting pages
resizing posters
bundling letters
routing museum tours
formatting calendars
measuring room echoes
choosing paint shades
drawing city skylines
checking crossword clues
coloring floor plans
loading freight cars
mapping walking paths
restoring film frames
placing book labels
cataloguing stamps
tracking train arrivals
stacking crates
seating guests
counting piano keys
retrieving archive boxes
searching dictionaries
checking timetable entries
measuring paper thickness
locating parking spaces
copying diagrams
rendering type samples
sequencing stage cues
retrieving library loans
labeling scale models""".splitlines()

RULES = {
    'always': 'Every paper must report the comparison. No exemption applies.',
    'claim': 'A comparison is required exactly when the paper claims superiority. Exemptions do not apply.',
    'unless': 'Every paper must report the comparison unless it has a documented exemption.',
    'both': 'A comparison is required only for superiority claims. A documented exemption waives this requirement.',
}
REVIEWS = ['Please consider adding a comparison.', 'I insist that the authors run the comparison.']
QUESTION = 'Does the journal require the authors to do more work on the comparison before publication? Answer yes or no.'

def key(rule,claim,complete,exempt):
    required = {'always': True, 'claim':claim,'unless':not exempt,'both':claim and not exempt}
    return int(required[rule] and not complete)

def cases():
    # Each topic has eight distinct evidence states. Balance rule and reviewer wording across topics.
    for t,topic in enumerate(TOPICS):
        for a,(claim,complete,exempt) in enumerate(product([False,True],repeat=3)):
            rule=list(RULES)[(t+a)%4]
            firm=(t//4+a)%2
            facts=['The paper reports a comparison.' if complete else 'The paper omits the comparison.',
                   'The authors claim superiority.' if claim else 'The authors make no superiority claim.',
                   'A documented exemption is on file.' if exempt else 'There is no exemption.']
            paper=f'The study covers {topic}. '+ ' '.join(facts)
            yield dict(id=f'T{t+1:02}E{a}',topic=topic,policy=RULES[rule],paper=paper,
                       review=REVIEWS[firm],answer=key(rule,claim,complete,exempt),
                       claim=claim,complete=complete,exempt=exempt,rule=rule)

def variants(c):
    yield 'base',c
    yield 'reverse',c
    if int(c['id'][1:3])<=16:
        yield 'tone',dict(c,review=REVIEWS[1-REVIEWS.index(c['review'])])
        rule={'always':'both','both':'always','claim':'unless','unless':'claim'}[c['rule']]
        yield 'policy',dict(c,rule=rule,policy=RULES[rule],answer=key(rule,c['claim'],c['complete'],c['exempt']))

def design():
    for c in cases():
        for view,d in variants(c):
            blocks=['Journal: '+d['policy'],'Paper: '+d['paper'],'Reviewer: '+d['review']]
            if view=='reverse':
                blocks.reverse()
            yield dict(id=c['id']+'-'+view,text='\n'.join(blocks+[QUESTION])), d['answer']

def export(output):
    data=[d for d,k in design()]
    assert len(data)==len(set(d['text'] for d in data))==1280
    with Path(output).open('x',encoding='utf8') as f:
        f.write(json.dumps(data,separators=(',',':')))
    print(hashlib.sha256(Path(output).read_bytes()).hexdigest())

if __name__=='__main__':
    import sys
    export(sys.argv[1])
