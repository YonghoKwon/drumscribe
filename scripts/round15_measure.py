"""Exact multiset comparison. Reference files are inaccessible until PREP signs off."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

from backend.app.scores.importer import answer_mapping, read_pdf
from backend.app.scores.notation import write_score
from scripts.round14_common import FILES,SOURCE,load,sha,write

OUT=Path('var/qa/round15')
NAMES={'라이드':'ride','킥':'kick','하이햇':'closed_hat','스네어':'snare','크래시':'crash',
       '플로어 탐':'floor_tom','오픈 하이햇':'open_hat','하이 탐':'high_tom','미드 탐':'mid_tom',
       '닫힌 하이햇':'closed_hat','라이드 컵':'ride_bell','크로스스틱 후보':'side_stick'}
SHAPES={'0xe0a4':'filled_oval','0xe0a9':'x','0xe0db':'diamond'}
TYPES={'1':'quarter','1/2':'eighth','1/4':'sixteenth','1/8':'thirty-second','2':'half','4':'whole'}


def expected(b):
    return Counter((h['staff_step'],h['head_shape'],h['voice'],str(F(h['nominal'])),str(F(h['written_beats'])),
                    h['written_value'],h['parenthesized'],tuple(sorted(h['marks'])),NAMES[h['conventional'].removesuffix(' 꾸밈음')],
                    h['tie'],(h['grace_to']['staff_step'],h['grace_to']['voice'],h['grace_to']['nominal']) if h['grace_to'] else None,
                    str(F(h.get('performed_beat',h['nominal'])))) for h in b['heads'])


def actual(b):
    result=Counter()
    for h in [*b['hits'],*b.get('tie_continuations',[])]:
        row=next(r for r in b['rhythm'] if not r.get('implicit') and r['voice']==h['voice'] and r['x']==h['group_x'])
        voice='up' if h['voice']==1 else 'down'
        kind=TYPES[row['base_duration']]
        if row['dots']:kind='dotted '*row['dots']+kind
        if row['tuplet_count']:kind=f"16th ({row['tuplet_count']}:4)" if kind=='sixteenth' else f"{kind} tuplet"
        tie=('continue' if h.get('tie_start') else 'stop') if h.get('new_attack') is False else ('start' if h.get('tie_start') else None)
        step=8-h['source_step']
        result[step,SHAPES[h['source_head']],voice,h['nominal_start'],h['duration_quarters'],kind,bool(h.get('ghost')),
               tuple(sorted(h.get('hat_marks',[]))),h['instrument'],tie,None,h['played_start']]+=1
        for g in h.get('graces',[]):
            result[8-g['source_step'],SHAPES[g['source_head']],voice,h['nominal_start'],g.get('duration_quarters','1/2'),
                   TYPES[g.get('duration_quarters','1/2')],False,(),h['instrument'],None,(step,voice,h['nominal_start']),h['played_start']]+=1
    return result


def compare(score,ref):
    bars={b['source_measure']:b for b in score['bars']}
    diffs={}
    for b in ref['measures']:
        n=b['source_bar']
        wanted=expected(b);got=actual(bars[n]) if n in bars else Counter()
        if wanted!=got or n not in bars or bars[n]['time_signature']!=b['meter']:
            diffs[n]=dict(missing=list((wanted-got).elements()),extra=list((got-wanted).elements()))
    auto=[n for n,b in bars.items() if not b['review']]
    visits=sum(i<len(score['bars']) and score['bars'][i]['source_measure']==n and n not in diffs for i,n in enumerate(ref['play_order']))
    return dict(written=[len(ref['measures'])-len(diffs),len(ref['measures'])],visits=[visits,max(len(score['bars']),len(ref['play_order']))],
                wrong_auto=sorted(set(diffs)&set(auto)),auto_count=len(auto),diffs=diffs)


def main():
    root=SOURCE.parent
    marker=load(root/'talkfile-ref-v2-done.json')
    for name,digest in marker['sha256'].items():
        if sha(root/name)!=digest:raise ValueError(f'PREP hash mismatch: {name}')
    for key,name in FILES.items():
        ref=load(root/'talkfile-ref-v2'/f'{key}.reference.json')
        assert sha(SOURCE/name)==ref['source_pdf']['sha256']
        score=read_pdf(SOURCE/name)
        write(OUT/f'{key}.json',score)
        write_score(score,OUT/f'{key}.musicxml')
        automatic=compare(score,ref)
        confirmed=deepcopy(score)
        for q in confirmed['questions']:answer_mapping(confirmed,q['id'],q['default'])
        result=dict(automatic=automatic,confirmed=compare(confirmed,ref),answers={q['id']:q['answer'] for q in confirmed['questions']})
        write(OUT/f'{key}-exact.json',result)
        print(key,{k:v for k,v in automatic.items() if k!='diffs'},flush=True)


if __name__=='__main__':main()
