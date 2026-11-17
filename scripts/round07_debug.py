from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.round07_pdf_eval import OUT
for song,level in [('shutdown',1),('shutdown',2),('gaehwa',1),('gaehwa',2),('gaehwa',3),('cheongrok',2)]:
    score=json.loads((OUT/song/f'lv{level}/import.json').read_text(encoding='utf-8'))
    diff=json.loads((OUT/song/f'lv{level}/differences.json').read_text(encoding='utf-8'))
    print(song,level,'missing',diff['missing'][:20],'extra',diff['extra'][:20])
    print('bad duration',[(b['number'],b['duration_quarters'],b['rhythm'],b['text']) for b in score['bars'] if not b['duration_valid']][:2])
    print('open text',[(b['number'],b['text']) for b in score['bars'] if 'pen' in b['text'] or 'PEN' in b['text']][:6])
