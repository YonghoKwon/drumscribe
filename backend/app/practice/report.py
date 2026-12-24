"""Display and retry guidance derived from the final grading output."""
from bisect import bisect_right
from collections import Counter
from itertools import accumulate

from backend.app.practice.compare import FAMILIES, MIN_MATCHED


ISSUES = ('missed', 'late', 'early')
STATUSES = ('ok', *ISSUES)
INSTRUMENTS = {
    'kick': '킥', 'snare': '스네어', 'hat': '하이햇', 'tom': '탐',
    'cymbal': '심벌', 'other': '타악기',
}


def _score_counts(score):
    bars = score['notation']['bars']
    boundaries = list(accumulate(bar['ticks'] for bar in bars))
    counts = [0] * len(bars)
    for note in score['events']:
        if note.get('instrument') not in FAMILIES or note.get('grid_tick') is None:
            continue
        tick = int(note['grid_tick']) + (note.get('subtick') or 0) / 2
        counts[min(bisect_right(boundaries, tick), len(bars) - 1)] += 1
    return counts


def _practice_range(start, end, counts):
    left, right = start - 1, end - 1
    total = sum(counts[left:right + 1])
    while total < MIN_MATCHED and (left > 0 or right < len(counts) - 1):
        if left > 0:
            left -= 1
            total += counts[left]
        if total < MIN_MATCHED and right < len(counts) - 1:
            right += 1
            total += counts[right]
    return {'start_bar': left + 1, 'end_bar': right + 1}


def _state(counts, extra):
    total = sum(counts.values())
    if not total:
        return 'rest'
    if (total - counts['missed']) * 10 < total * 3 and extra * 2 >= total:
        return 'unclear'
    if counts['ok'] * 5 >= total * 4:
        return 'ok'
    return max(ISSUES, key=counts.__getitem__)


def _recommendations(measures, mistakes, score_counts):
    groups = []
    for measure in measures:
        if measure['state'] not in ISSUES:
            continue
        number = measure['bar']
        if groups and groups[-1][-1] == number - 1 and len(groups[-1]) < 4:
            groups[-1].append(number)
        else:
            groups.append([number])
    ranked = sorted(groups, key=lambda group: (-sum(len(mistakes[bar]) for bar in group), group[0]))
    cards = []
    for group in ranked[:3]:
        errors = [note for bar in group for note in mistakes[bar]]
        statuses = Counter(note['status'] for note in errors)
        status = max(ISSUES, key=statuses.__getitem__)
        families = Counter(note.get('family', 'other') for note in errors if note['status'] == status)
        family = min(families, key=lambda name: (-families[name], name))
        verb = {'missed': '개를 빠뜨렸어요', 'late': '개가 늦었어요', 'early': '개가 빨랐어요'}[status]
        start, end = group[0], group[-1]
        cards.append(dict(start_bar=start, end_bar=end, status=status,
                          reason=f"{INSTRUMENTS.get(family, '타악기')} {families[family]}{verb}",
                          practice_range=_practice_range(start, end, score_counts)))
    return cards


def _headline(ratio):
    if ratio is None:
        return '판단하기 어려워요'
    for threshold, sentence in ((.95, '아주 잘 맞았어요'), (.85, '대체로 잘 맞았어요'),
                                (.65, '흔들린 곳이 있어요')):
        if ratio >= threshold:
            return sentence
    return '다시 맞춰 볼 곳이 많아요'


def _focus(cards, ratio):
    if not cards:
        if ratio is None:
            return '악보와 맞는 소리를 충분히 찾지 못했어요'
        return '틀린 마디가 없어요'
    card = cards[0]
    start, end = card['start_bar'], card['end_bar']
    label = str(start) if start == end else f'{start}~{end}'
    ending = {'missed': '빠뜨린 음이 있어요', 'late': '늦어졌어요', 'early': '빨라졌어요'}
    return f"{label}마디에서 {ending[card['status']]}"


def build_report(result, *, score=None, whole_score=None):
    region = result.get('range') or {}
    stored_measures = result['measures']
    start = region.get('start_bar') or stored_measures[0]['index'] + 1
    end = region.get('end_bar') or stored_measures[-1]['index'] + 1
    notes = result['notes']
    by_bar = {}
    cursor = 0
    for row in stored_measures:
        count = sum(row[status] for status in STATUSES)
        by_bar[row['index'] + 1] = (notes[cursor:cursor + count], row.get('extra', 0))
        cursor += count
    written_counts = _score_counts(score) if score else [len(by_bar.get(bar, ([], 0))[0])
                                                         for bar in range(1, end + 1)]
    if whole_score is None:
        whole_score = start == 1 and end == len(written_counts)
    last_played = max((bar for bar, (hits, _) in by_bar.items()
                       if hits and 2 * sum(note['status'] != 'missed' for note in hits) >= len(hits)), default=None)
    ended_early = bool(whole_score and last_played and any(written_counts[last_played:]))
    last_tick = None
    if ended_early:
        last_tick = max(note['grid_tick'] for note in by_bar[last_played][0] if note['status'] != 'missed')

    scored = Counter()
    measures, mistakes = [], {}
    excluded = 0
    for bar in range(start, end + 1):
        hits, extra = by_bar.get(bar, ([], 0))
        if ended_early and bar > last_played:
            state = 'not_played'
        else:
            if last_tick is not None and bar == last_played:
                hits = [note for note in hits if note['grid_tick'] <= last_tick]
            counts = Counter(note['status'] for note in hits)
            state = _state(counts, extra)
            if state == 'unclear':
                excluded += 1
            else:
                scored.update(counts)
            mistakes[bar] = [note for note in hits if note['status'] != 'ok']
        measures.append({'bar': bar, 'state': state})

    total = sum(scored.values())
    ratio = scored['ok'] / total if total else None
    cards = _recommendations(measures, mistakes, written_counts)
    target_bpm = region.get('start_bpm')
    if target_bpm is None and score:
        target_bpm = score['notation']['bars'][start - 1].get('bpm')
    return dict(start_bar=start, end_bar=end, last_played_bar=last_played, ended_early=ended_early,
                target_bpm=target_bpm or result['score_bpm'], played_bpm=result['played_bpm'],
                ok_ratio=ratio, counts={status: scored[status] for status in STATUSES},
                top_issues=sorted(ISSUES, key=lambda status: -scored[status])[:2],
                excluded_measures=excluded, measures=measures, cards=cards,
                headline=_headline(ratio), focus=_focus(cards, ratio))
