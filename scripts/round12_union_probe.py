from scripts.round12_common import *
from scripts.round12_signal import summarize
from scripts.round10_real import coalesce
from scripts.round08_reference import union_times
import bisect
rows=[]
for path in MEDIA.glob('real/*/lv*/*/weak-candidate-output.json'):
    song,lv,sr=path.parts[-4:-1];level=int(lv[2:]);sr=int(sr)
    old=read(ROOT/f'var/real/round10/real/{song}/lv{level}/{sr}/output.json')['onsets']
    candidate=read(path)['onsets'];times=sorted(e['time'] for e in old);extra=[]
    for e in candidate:
        i=bisect.bisect_left(times,e['time'])
        if all(abs(times[j]-e['time'])>.100 for j in (i-1,i) if 0<=j<len(times)):extra.append(e)
    result=coalesce(e['time'] for e in sorted(old+extra,key=lambda e:e['time']))
    truth=union_times(read(ROOT/f'var/real/round10/inputs/{song}/lv{level}/reference-overlay.json'))
    starts=read(path.parent/'sound-starts.json')['times']
    row=dict(song=song,level=level,sample_rate=sr,added=len(extra),**summarize(truth,starts,result),before=summarize(truth,starts,coalesce(e['time'] for e in old)))
    rows.append(row)
write(OUT/'union-probe.json',rows)
for r in sorted(rows,key=lambda r:(r['song'],r['level'],r['sample_rate'])):print(r['song'],r['level'],r['sample_rate'],r['added'],round(r['before']['recall'],3),round(r['recall'],3),round(r['before']['p95_ms'],1),round(r['p95_ms'],1))
