"""All declared tuning levels; exact ROUND-08 metric and references unchanged."""
from scripts.round10_common import *
from scripts.round08_pdf import BASE,PATTERNS,metric
from backend.app.scores.importer import read_pdf

def main():
    rows=[]
    for song,level in TUNING:
        dest=MEDIA/'pdf'/song/f'lv{level}'
        score=read_pdf(next(BASE.glob(PATTERNS[song].format(level=level))));write(dest/'import.json',score)
        refpath=SOURCE/song/f'lv{level}.reference.v2.json'
        if not refpath.exists():refpath=SOURCE/song/f'lv{level}.reference.json'
        ref=read(refpath);current=metric(score,ref)['P2']['f1']
        old=metric(read(ROOT/f'var/qa/round09/pdf/{song}/lv{level}/import.json'),ref)['P2']['f1']
        round08=metric(read(ROOT/f'var/qa/round08/pdf/{song}/lv{level}/import.json'),ref)['P2']['f1']
        row=dict(song=song,level=level,before=old,automatic=current,round08=round08,
                 no_regression=current>=old,questions=len(score['questions']),mapping=score.get('mapping',score.get('instrument_mapping')))
        row['P2_pass']=current>=.98 and current>=round08;rows.append(row);write(OUT/'pdf/tuning.json',rows);print(row,flush=True)
    protection()

if __name__=='__main__':main()
