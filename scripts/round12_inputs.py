"""Read existing tuning inputs without writing into earlier round directories."""
from scripts.round12_common import *
from pathlib import Path
from scripts.round07_live_prepare import stem
from scripts.round08_pdf import BASE,PATTERNS
from shutil import copyfile
TUNING_ALL=TUNING+[('anigeunde',n) for n in (1,2,3)]

def tuning_input(song,level):
    if (song,level) not in TUNING_ALL:raise ValueError('Not tuning')
    if song=='anigeunde':
        item=read(ROOT/f'var/real/round10/confirmation-inputs/{song}/lv{level}/meta.json')
    else:
        ref=ROOT/f'var/real/round10/inputs/{song}/lv{level}/reference-overlay.json'
        if song in ('hama','oort'):
            source=read(ROOT/f'var/qa/round08/confirmation-inputs/{song}/lv{level}/meta.json')['stem']
        else:source=str(stem(song,level))
        item=dict(song=song,level=level,stem=source,reference=str(ref),offset=read(ref)['first_downbeat_seconds'],
            score=str(ROOT/f'var/real/round10/pdf/{song}/lv{level}/import.json'),pdf=str(next(BASE.glob(PATTERNS[song].format(level=level)))))
    dest=MEDIA/f'real/{song}/lv{level}/44100';dest.mkdir(parents=True,exist_ok=True)
    original=ROOT/f'var/real/round10/real/{song}/lv{level}/44100/offline.json'
    if original.exists() and not (dest/'offline.json').exists():copyfile(original,dest/'offline.json')
    return item
