"""All 16 tuning levels only; original exact-position metric unchanged."""
from copy import deepcopy
from scripts.round09_common import *
from scripts.round08_pdf import BASE,PATTERNS,metric
from backend.app.scores.importer import read_pdf,answer_mapping
from backend.app.scores.notation import write_score
import xml.etree.ElementTree as ET

def main():
    rows=[]
    for song,level in TUNING:
        dest=OUT/'pdf'/song/f'lv{level}'
        score=read_pdf(next(BASE.glob(PATTERNS[song].format(level=level))))
        write(dest/'import.json',score)
        ref_path=SOURCE/song/f'lv{level}.reference.v2.json'
        if not ref_path.exists():ref_path=SOURCE/song/f'lv{level}.reference.json'
        ref=read(ref_path);automatic=metric(score,ref);answered=deepcopy(score)
        for q in answered['questions']:answer_mapping(answered,q['id'],'closed_hat')
        manual=metric(answered,ref)
        old=read(ROOT/f'var/qa/round08/pdf/{song}/lv{level}/import.json')
        previous=metric(old,ref)['P2']['f1']
        write_score(score,dest/'score.musicxml')
        tree=ET.parse(dest/'score.musicxml')
        illegal=[n.findtext('type') for n in tree.findall('.//note') if n.find('beam') is not None and n.findtext('type') not in ('eighth','16th','32nd')]
        row=dict(song=song,level=level,reference=ref_path.name,automatic=automatic['P2']['f1'],
                 answered_hat=manual['P2']['f1'],round08=previous,questions=len(score['questions']),illegal_beams=illegal)
        row['P2_pass']=row['automatic']>=.98 and row['automatic']>=previous
        rows.append(row);write(OUT/'pdf/tuning.json',rows);print(row,flush=True)
    protection()

if __name__=='__main__':main()
