"""Compare the 18 published MS3 editions on their available reference fields."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
import json

from backend.app.scores.importer import answer_mapping, read_pdf
from scripts.round14_common import load, write
from scripts.round15b_legacy import BASELINE
from scripts.round16_compare import ROOT
from scripts.round16b_legacy import measure
from scripts.round17_development import OUT


def edition(row):
    key = row['key']
    song, level, _ = key.split('-')
    stem = level if song == 'neoreul' else 'lv'+level
    choices = [ROOT/song/(stem+suffix) for suffix in ('.reference.v2.json','.reference.json')]
    reference = next((path for path in choices if path.exists()),None)
    if reference is None:
        return None
    ref = json.loads(reference.read_text('utf8'),parse_float=Fraction)
    score = read_pdf(BASELINE/row['source'],retain_notation=True)
    write(OUT/(key+'.json'),score)
    generic = any(h['instrument']=='hat' for b in ref['bars'] for h in b['hits'])

    def states():
        result = []
        for target in ref['bars']:
            n = target['number']
            bar = score['bars'][n-1]
            state = measure(bar,target,generic)
            if bar['time_signature'] != target.get('time_signature',ref['time_signature']):
                state = '박자표'
            result.append((n,state,bool(bar['review'])))
        return result

    before = states()
    answers = {}
    for q in score['questions']:
        ranked = []
        for choice in q['choices']:
            answer_mapping(score,q['id'],choice)
            correct = sum(state=='부분 일치' for _,state,_ in states())
            ranked.append((correct, choice == q.get('default'), choice))
        chosen = max(ranked)[2]
        answers[q['id']] = chosen
        answer_mapping(score,q['id'],chosen)
    return dict(key=key,before=before,after=states(),answers=answers)


def editions():
    rows = load(BASELINE/'var/qa/round14/regression-after.json')
    yield from (r for r in rows if r['key'].endswith('-text'))
    for source in load(ROOT/'neoreul/sources.json'):
        yield dict(key='neoreul-'+source['version']+'-text',source=source['path'])


if __name__ == '__main__':
    with ProcessPoolExecutor(3) as pool:
        write(OUT/'legacy.json',[r for r in pool.map(edition,editions()) if r])
