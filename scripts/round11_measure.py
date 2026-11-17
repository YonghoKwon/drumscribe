"""Fixed ROUND-11 metrics; no reference editing and no adaptive song selection."""
import hashlib
import json
from pathlib import Path
import time
import pdfplumber
from pypdf import PdfReader
from backend.app.scores.importer import read_pdf
from evaluation.real import grids,set_score
from scripts.round11_probe import BASE,OUT,SOURCE,write
from scripts.round11_corpus import digest

def load(p):return json.loads(p.read_text(encoding='utf-8'))

def metric(score,ref):
    raw=[dict(instrument=h['instrument'],onset=ref['first_downbeat_seconds']+((b['number']-1)*16+h['tick'])*15/ref['bpm']) for b in score['bars'] for h in b['hits']]
    rr,pp=grids(ref,raw,ref['first_downbeat_seconds']+len(score['bars'])*240/ref['bpm'])
    first=score['bpm']==ref['bpm'] and score['time_signature']==ref['time_signature'] and len(score['bars'])==ref['unfolded_total_measures']
    tempo_mismatches=sum(b.get('bpm',score['bpm'])!=r.get('bpm',ref['bpm']) for b,r in zip(score['bars'],ref['bars']))
    signature_mismatches=sum(b.get('time_signature',score['time_signature'])!=r.get('time_signature',ref['time_signature']) for b,r in zip(score['bars'],ref['bars']))
    return dict(P1=first and tempo_mismatches==0 and signature_mismatches==0,P1_first=first,tempo_mismatches=tempo_mismatches,signature_mismatches=signature_mismatches,P2=set_score(rr,pp),
                instruments={i:set_score({x for x in rr if x[2]==i},{x for x in pp if x[2]==i}) for i in sorted({x[2] for x in rr|pp})})

def grid(score):return {(b['number'],h['tick'],h['instrument']) for b in score['bars'] for h in b['hits']}

def inventory(path):
    with pdfplumber.open(path) as pdf:
        return dict(pages=len(pdf.pages),chars=sum(len(p.chars) for p in pdf.pages),fonts=sum(len(p['/Resources'].get('/Font',{})) for p in PdfReader(path).pages),images=sum(len(p.images) for p in pdf.pages),
                    curves=sum(len(p.curves) for p in pdf.pages),lines=sum(len(p.lines) for p in pdf.pages),rects=sum(len(p.rects) for p in pdf.pages),
                    cubics=sum(sum(x[0]=='c' for x in c['path']) for p in pdf.pages for c in p.curves))

def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--real',action='store_true');args=parser.parse_args()
    rows=[]
    for item in ([] if args.real else load(OUT/'baseline.json')):
        song=item['song'];level=item['level'];dest=OUT/'corpus'/song
        text=load(dest/f'lv{level}.text.json');start=time.monotonic()
        source_sha=hashlib.sha256(Path(item['source']).read_bytes()).hexdigest()
        row=dict(song=song,level=level,source_sha256=source_sha,text_hash_unchanged=digest(read_pdf(item['source']))==item['hash'],inventory=inventory(item['outline']))
        try:
            outline=read_pdf(item['outline']);write(dest/f'lv{level}.outline.json',outline)
            refs=[SOURCE/song/f'lv{level}.reference{suffix}.json' for suffix in ('.v2','')]
            reference=next((p for p in refs if p.exists()),None)
            p1_text=all(outline[k]==text[k] for k in ('bpm','time_signature','unfolded_order'))
            row.update(bpm=outline['bpm'],measures=len(outline['bars']),text_bpm=text['bpm'],text_measures=len(text['bars']),P1_vs_text=p1_text,
                       agreement=set_score(grid(text),grid(outline)),duration_valid=sum(b['duration_valid'] for b in outline['bars']),review_bars=sum(bool(b['review']) for b in outline['bars']))
            if reference:
                before=hashlib.sha256(reference.read_bytes()).hexdigest();ref=load(reference)
                row.update(reference=str(reference),reference_sha256=before,text=metric(text,ref),outline=metric(outline,ref))
                row['delta']=row['outline']['P2']['f1']-row['text']['P2']['f1']
                row['O1']=p1_text and row['outline']['P1'] and abs(row['delta'])<=.005
                assert hashlib.sha256(reference.read_bytes()).hexdigest()==before
            else:row.update(reference=None,O1=False,reason='정답 없음; 글자 결과와의 구조/격자 일치만 별도 측정')
        except Exception as exc:row.update(error=repr(exc),O1=False)
        assert source_sha==hashlib.sha256(Path(item['source']).read_bytes()).hexdigest()
        row['seconds']=time.monotonic()-start;rows.append(row);write(OUT/'metrics.json',rows)
        print(song,level,'O1',row['O1'],'bpm',row.get('bpm'),'bars',row.get('measures'),'delta',row.get('delta'),'agree',row.get('agreement',{}).get('f1'),row.get('error',''),flush=True)
    real=[]
    for path in sorted(BASE.glob('*너를*pdf')):
        row=dict(file=path.name,inventory=inventory(path));dest=OUT/'real'/path.stem
        try:
            score=read_pdf(path,render_dir=dest);write(dest/'score.json',score)
            n=len(score['bars']);valid=sum(b['duration_valid'] for b in score['bars'])
            row.update(bpm=score['bpm'],written=score['written_measure_count'],measures=n,duration_valid=valid,ratio=valid/n,review_bars=sum(bool(b['review']) for b in score['bars']),O2=valid/n>=.95)
        except Exception as exc:row.update(error=repr(exc),O2=False)
        real.append(row);write(OUT/'real.json',real);print('REAL',row,flush=True)

if __name__=='__main__':main()
