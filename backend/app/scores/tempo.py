"""Place printed tempo instructions against the nearest staff system."""
import re
from collections import defaultdict
from fractions import Fraction

TEMPO_WORDS = re.compile(r"\brit(?:ardando)?\b\.?|\baccel(?:erando)?\b\.?|점점\s*(?:느리게|빠르게)", re.I)


def assign_tempo_words(page, staffs, bars):
    for direction in getattr(page,'tempo_directions',[]):
        for staff,bar in zip(staffs,bars):
            if abs(staff['top']-direction['staff_top'])<.1 and staff['x0']<=direction['x']<staff['x1']:
                bar['tempo_word']=direction['word']
    lines = defaultdict(list)
    for char in page.chars:
        if len(char['text']) == 1 and ord(char['text']) < 0xE000:
            lines[round(char['top'])].append(char)
    for chars in lines.values():
        chars.sort(key=lambda c: c['x0'])
        for match in TEMPO_WORDS.finditer(''.join(c['text'] for c in chars)):
            first = chars[match.start()]
            x, y = first['x0'], (first['top'] + first['bottom']) / 2
            candidates = [(min(abs(y-st['bottom']), abs(y-st['top'])), bar)
                          for st, bar in zip(staffs, bars) if st['x0'] <= x < st['x1']
                          and st['top']-7*st['space'] < y < st['bottom']+7*st['space']]
            if candidates:
                bar = min(candidates, key=lambda c: c[0])[1]
                bar['tempo_word'] = match.group().strip()


def practice_tempi(bars, initial):
    """Use a bar-wise linear beat-period estimate only between compatible marks."""
    start = None
    current = initial
    for end, bar in enumerate(bars):
        if 'printed_bpm' in bar:
            target = bar['printed_bpm']
            if start is not None and (target-current) * sign > 0:
                lengths = []
                for item in bars[start:end]:
                    n, d = map(int, item['time_signature'].split('/'))
                    lengths.append(float(Fraction(item.get('pickup_quarters', Fraction(n*4, d)))))
                elapsed = 0
                total = sum(lengths)
                for item, length in zip(bars[start:end], lengths):
                    midpoint = (elapsed + length / 2) / total
                    item['practice_bpm'] = 1 / ((1-midpoint)/current + midpoint/target)
                    elapsed += length
            current = target
            start = None
        if word := bar.get('tempo_word'):
            if word.lower().strip()=='a tempo':
                start = None
                continue
            start = end
            sign = 1 if re.search('accel|빠르게', word, re.I) else -1


def practice_bpm(bar, initial):
    return bar.get('practice_bpm', bar.get('bpm', initial))
