"""One import, literal comparison, then one set of score-wide answers."""
from collections import Counter, defaultdict

from backend.app.scores.importer import answer_mapping
from backend.app.scores.interpretation import applies, heads
from scripts.round16b_compare import evaluate, fraction, wanted_heads


def reference_answers(score, references):
    # Vote on written heads at the same position. A repeated visit must not
    # give one interpretation of the very same printing extra weight.
    unique = {b['source_measure']: b for b in score['bars']}
    votes = defaultdict(Counter)
    for ordinal, expected in references:
        by_position = defaultdict(list)
        for step, position, instruments in expected:
            by_position[step,position].append(instruments)
        for h in heads(unique.get(ordinal, {'hits': []})):
            position = fraction(h['nominal_start'])
            candidates = by_position.get((8-h['source_step'],position), [])
            if len(candidates) != 1:
                continue
            for q in score['questions']:
                if not applies(q,h):
                    continue
                for choice in q['choices']:
                    name = h['instrument'] if choice == 'as_read' else choice
                    if q['id'] in ('arrow_break_scope','section_scope','reentry_scope','silence_scope','fill_scope','open_text_scope','fill_open_text_scope'):
                        name = 'open_hat' if choice == 'persistent' else 'closed_hat'
                    elif choice == 'closed_hat' and q['id'] != 'double_control' and h['instrument'] == 'open_hat':
                        name = 'open_hat'
                    if name in candidates[0]:
                        votes[q['id']][choice] += 1
    answers = {}
    for q in score['questions']:
        default = q.get('default', q['choices'][0])
        answers[q['id']] = max(q['choices'], key=lambda c: (votes[q['id']][c], c == default))
    return answers


def answered_reference(score, ref):
    # Narrow an explicitly alternative reference only when an answered kit
    # question covers that printed head and the answer is among its choices.
    from copy import deepcopy
    from scripts.round16_compare import NAMES
    result = deepcopy(ref)
    unique = {b['source_measure']: b for b in score['bars']}
    for ordinal, measure in enumerate(result['measures'],1):
        for target in measure['heads']:
            names = (target.get('conventional') or '').split(' 또는 ')
            if len(names) < 2:
                continue
            matches = [h for h in heads(unique.get(ordinal, {'hits': []}))
                       if 8-h['source_step'] == target['staff_step'] and
                       fraction(h['nominal_start']) == fraction(target['nominal']) and
                       any(q.get('answer') and q.get('step') is not None and applies(q,h) for q in score['questions'])]
            if len(matches) == 1:
                for name in names:
                    if NAMES.get(name) == matches[0]['instrument']:
                        target['conventional'] = name
                        break
    return result


def measure(score, ref):
    before = evaluate(score,ref)
    targets = []
    for i,m in enumerate(ref['measures'],1):
        try:
            printed = [(h[0],h[1],h[4]) for h in wanted_heads(m)]
        except (KeyError, TypeError, ValueError):
            # evaluate retains the unknown bar in the denominator.
            continue
        targets.append((i,printed))
    answers = reference_answers(score,targets)
    if 'cue_cross' in answers:
        votes = Counter()
        unique = {b['source_measure']: b for b in score['bars']}
        for i, m in enumerate(ref['measures'], 1):
            printed = {(8-h['source_step'], fraction(h['nominal_start']), h['voice'])
                       for h in heads(unique.get(i, {'hits': []})) if h.get('printed_small_cross')}
            for h in m['heads']:
                if (not h['grace_to'] and (h['staff_step'], fraction(h['nominal']),
                        {'up': 1, 'down': 2}.get(h['voice'])) in printed):
                    votes['cue_size' if 'small_head' in h['marks'] else 'normal_size'] += 1
        answers['cue_cross'] = 'normal_size' if votes['normal_size'] > votes['cue_size'] else 'cue_size'
    for scope in ('accent_scope','drum_accent_scope'):
        if scope not in answers:
            continue
        unique={b['source_measure']:b for b in score['bars']}
        votes=Counter()
        for i,m in enumerate(ref['measures'],1):
            targets=defaultdict(list)
            for h in m['heads']:
                targets[h['staff_step'],fraction(h['nominal']),h['voice']].append(h)
            for h in heads(unique.get(i,{'hits':[]})):
                if not applies({'id':scope},h):
                    continue
                matches=targets[8-h['source_step'],fraction(h['nominal_start']),{1:'up',2:'down'}[h['voice']]]
                if len(matches)==1:
                    votes['whole_chord' if set(matches[0]['marks']) & {'accent','>'} else 'upper_head']+=1
        answers[scope]='upper_head' if votes['upper_head']>votes['whole_chord'] else 'whole_chord'
    for key, choice in answers.items():
        answer_mapping(score,key,choice)
    after = evaluate(score,answered_reference(score,ref))
    # A question on another printed bar cannot account for a silent mismatch.
    # Credit the score question only when its answer actually resolves this visit.
    scoped = {n for q in score['questions'] if q.get('answer')
              for n in q.get('affected_measures', [])}
    before['question_resolved'] = [
        visit for visit in before['wrong_auto'] if visit <= min(len(score['bars']), len(ref['play_order']))
        and (ordinal := score['bars'][visit-1]['source_measure']) in scoped
        and after['written_states'][ordinal-1][1] == 'exact'
        and ordinal <= len(ref['measures'])
        and ref['measures'][ordinal-1]['source_bar'] == ref['play_order'][visit-1]]
    return dict(before=before,answers=answers,after=after,
                source_bars=[m['source_bar'] for m in ref['measures']])
