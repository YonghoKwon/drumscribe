"""Include the two old levels with no references in P3's complete scope.

Uses the frozen importer and the same exact duration/99% rule. No held-out
data, references, thresholds or code selections are involved.
"""
from collections import Counter
from scripts.round08_common import *
from scripts.round08_pdf import BASE,PATTERNS
from backend.app.scores.importer import read_pdf

def main():
    rows=read(OUT/'pdf/robustness.json')
    for song,level in [('shutdown',3),('cheongrok',3)]:
        path=next(BASE.glob(PATTERNS[song].format(level=level)))
        assert not any(r['pdf']==path.name for r in rows),'Supplement already measured; read stored results'
        score=read_pdf(path);old=read(runtime.VAR/'qa/round07/pdf'/song/f'lv{level}/import.json')
        dest=OUT/'pdf/robustness'/path.stem;write(dest/'import.json',score)
        counts=Counter();classified=[]
        for b in old['bars']:
            if b['duration_valid']:continue
            if any(g['beams']==3 for g in b['rhythm']):cause='tremolo_or_partial_beam'
            elif any(t in b['text'] for t in ('3','5','6','7')):cause='tuplet_or_small_rhythmic_head'
            elif any(h.get('flam') for h in b['hits']):cause='grace_or_voice_grouping'
            else:cause='beam_dot_or_voice_unresolved'
            counts[cause]+=1
            current=score['bars'][b['number']-1]
            classified.append(dict(measure=b['number'],cause=cause,before=b['duration_quarters'],after=current['duration_quarters'],fixed=current['duration_valid']))
        write(dest/'classification.json',classified)
        total=len(score['bars']);valid=sum(b['duration_valid'] for b in score['bars'])
        row=dict(pdf=path.name,measures=total,duration_valid=valid,ratio=valid/total,P3=valid/total>=.99,
                 before_valid=sum(b['duration_valid'] for b in old['bars']),causes=dict(counts),
                 invalid_reviewed=all(b['review'] for b in score['bars'] if not b['duration_valid']),
                 scope='no reference supplied for this level; supplemental P3 coverage audit')
        rows.append(row);print(path.name,valid,total,row['P3'],flush=True)
    rows.sort(key=lambda r:r['pdf']);write(OUT/'pdf/robustness.json',rows)
    progress('P3 범위 보완','정답 없는 Shut down Lv3·청록 Lv3도 같은 frozen importer·파일별99% 기준으로 추가. 총48파일. 확인용 엔진/방법/게이트 불변, 재선택 없음.')

if __name__=='__main__':main()
