"""ROUND-11B regression/O2 metrics, never access the sealed neoreul reference."""
import argparse
import hashlib
from pathlib import Path
import time
from backend.app.scores.importer import read_pdf
from scripts.round11_measure import load,metric,grid,inventory,set_score
from scripts.round11_corpus import digest
from scripts.round11_probe import BASE,SOURCE,write,OUT as PREVIOUS

OUT=Path('var/qa/round11b')


def main():
    p=argparse.ArgumentParser();p.add_argument('--corpus',action='store_true');a=p.parse_args()
    if a.corpus:
        rows=[]
        previous={(r['song'],r['level']):r for r in load(OUT/'before/metrics.json')}
        for item in load(OUT/'before/baseline.json'):
            song=item['song'];lv=item['level'];start=time.monotonic()
            text=load(PREVIOUS/'corpus'/song/f'lv{lv}.text.json')
            source=Path(item['source']);source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
            score=read_pdf(item['outline']);write(OUT/'corpus'/song/f'lv{lv}.outline.json',score)
            before=previous[song,lv]
            row=dict(song=song,level=lv,text_hash_unchanged=digest(read_pdf(source))==item['hash'],
                     source_sha256=source_hash,P1_vs_text=all(score[k]==text[k] for k in ('bpm','time_signature','unfolded_order')),
                     agreement=set_score(grid(text),grid(score)),outline_hash=digest(score),
                     exact_round11_output=digest(score)==digest(load(PREVIOUS/'corpus'/song/f'lv{lv}.outline.json')))
            ref_path=next((SOURCE/song/f'lv{lv}.reference{suffix}.json' for suffix in ('.v2','') if (SOURCE/song/f'lv{lv}.reference{suffix}.json').exists()),None)
            if ref_path:
                ref_hash=hashlib.sha256(ref_path.read_bytes()).hexdigest();ref=load(ref_path)
                row.update(reference_sha256=ref_hash,text=metric(text,ref),outline=metric(score,ref))
                row['delta']=row['outline']['P2']['f1']-row['text']['P2']['f1']
                row['round11_f1']=before['outline']['P2']['f1']
                row['no_decrease']=row['outline']['P2']['f1']>=row['round11_f1'] and (row['outline']['P1'] or not before['outline']['P1'])
                assert ref_hash==hashlib.sha256(ref_path.read_bytes()).hexdigest()
            else:row.update(no_decrease=row['exact_round11_output'],reference=None)
            assert source_hash==hashlib.sha256(source.read_bytes()).hexdigest()
            row['seconds']=time.monotonic()-start;rows.append(row);write(OUT/'metrics.json',rows)
            print(song,lv,'same',row['exact_round11_output'],'no decrease',row['no_decrease'],flush=True)
        return
    rows=[]
    for i,path in enumerate(sorted(BASE.glob('*너를*pdf')),1):
        start=time.monotonic();sha=hashlib.sha256(path.read_bytes()).hexdigest()
        score=read_pdf(path);write(OUT/'real'/f'file-{i}.score.json',score)
        n=len(score['bars']);valid=sum(b['duration_valid'] for b in score['bars'])
        row=dict(file=path.name,sha256=sha,bpm=score['bpm'],written=score['written_measure_count'],measures=n,
                 duration_valid=valid,ratio=valid/n,O2=valid/n>=.95,review_bars=sum(bool(b['review']) for b in score['bars']),seconds=time.monotonic()-start)
        assert sha==hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append(row);write(OUT/'real.json',rows);print(row,flush=True)
        print('INVALID',[(b['source_measure'],b['duration_quarters'],b.get('voice_durations')) for b in score['bars'] if not b['duration_valid']],flush=True)


if __name__=='__main__':main()
