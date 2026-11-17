"""ROUND-14 private evidence paths; never inspect sealed PREP here."""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path

OUT = Path('var/qa/round14')
SOURCE = Path('C:/Project/drumscribe/var/real/talkfile')
FILES = {'geudae': '그대만 있다면.pdf', 'saranghagin': '사랑하긴 했었나요.pdf', 'sijak': '시작.pdf'}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def load(path):
    return path.read_text(encoding='utf-8') and json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def progress(stage, evidence, next_step):
    p = Path('docs/ai/progress/ROUND-14.md')
    s = p.read_text(encoding='utf-8')
    s += f'| {datetime.now().isoformat(timespec="seconds")} | {stage} | {evidence} | {next_step} |\n'
    p.write_text(s, encoding='utf-8', newline='\n')
    assert p.read_text(encoding='utf-8') == s and '진행' in s and '\ufffd' not in s


def summary(score):
    n = len(score['bars']); valid = sum(b['duration_valid'] for b in score['bars'])
    return dict(bpm=score['bpm'], time_signature=score['time_signature'], written=score['written_measure_count'],
                measures=n, valid=valid, ratio=valid/n, M1=valid/n >= .95,
                instruments=dict(Counter(h['instrument'] for b in score['bars'] for h in b['hits'])),
                invalid=[dict(measure=b['source_measure'], duration=b['duration_quarters'], voices=b.get('voice_durations')) for b in score['bars'] if not b['duration_valid']])
