"""Document-wide choices that preserve the printed engraving."""

def heads(bar):
    return [*bar['hits'], *bar.get('tie_continuations', [])]


def applies(question, hit):
    if question['id'] == 'marked_ring':
        return hit.get('marked_ring', False)
    if question['id'] == 'cue_cross':
        return hit.get('printed_small_cross', False)
    if question['id'] == 'fill_open_text_scope':
        return hit.get('after_fill_open_text', False)
    if question['id'] == 'drum_accent_scope':
        return hit.get('shared_drum_accent',False)
    if question['id'] == 'accent_scope':
        return hit.get('shared_accent',False)
    if question['id'] == 'open_text_scope':
        return hit.get('before_open_text',False)
    if question['id'] == 'reentry_scope':
        return hit.get('reentry_scope',False)
    if question['id'] == 'silence_scope':
        return hit.get('silence_scope',False)
    if question['id'] == 'fill_scope':
        return hit.get('fill_scope',False)
    if question['id'] == 'arrow_break_scope':
        return hit.get('arrow_break_scope', False)
    if question['id'] == 'section_scope':
        return hit.get('section_scope', False)
    if question['id'] == 'double_control':
        return set(hit.get('hat_marks', ())) == {'+', '○'} and hit.get('printed_instrument',hit['instrument']) in ('closed_hat', 'open_hat')
    if hit.get('named_cymbal') and question['id'].startswith('kit_'):
        return False
    return (hit.get('source_step') == question.get('step') and
            hit.get('source_head') in question.get('heads', [question.get('head')]))


def mixed_beam_drums(bar):
    # Check a change of lower drum within the same secondary beam.
    columns = {}
    for hit in heads(bar):
        symbol = hit.get('source_head')
        lane = symbol if symbol in ('0xe0a9', '0xe0b3') else hit['instrument']
        columns.setdefault(hit.get('group_x'), set()).add(lane)
    rhythm = bar.get('rhythm', [])
    return any(left.get('beams') == 1 and middle.get('beams') == right.get('beams') == 2
               and middle.get('beam_spans') and middle['beam_spans'] == right.get('beam_spans')
               and columns.get(left['x']) == {'0xe0b3', 'snare'}
               and columns.get(middle['x']) == {'0xe0a9', 'kick'}
               and columns.get(right['x']) == {'snare'}
               for left, middle, right in zip(rhythm, rhythm[1:], rhythm[2:]))


def alternating_cymbal_kicks(bar):
    """Locate adjacent kicks under a beamed change of cymbal head shape."""
    chords = {}
    for hit in heads(bar):
        key = hit.get('voice'), hit.get('group_x')
        chords.setdefault(key, set()).add((hit['instrument'], hit.get('source_head')))
    previous = {}
    for row in bar.get('rhythm', []):
        voice = row.get('voice')
        chord = chords.get((voice, row.get('x')), set())
        shapes = {shape for _, shape in chord}
        span = row.get('beam_spans')
        if (span and previous.get(voice) == (span, True)
                and ('kick', '0xe0a4') in chord and '0xe0a9' in shapes):
            return True
        previous[voice] = span, ('kick', '0xe0a4') in chord and '0xe0db' in shapes
    return False


def _scan_ring_mapping(bars):
    """A circled X in the hat register can indicate an open stroke or a crash."""
    register = [h for b in bars for h in heads(b) if h.get('source_step') == -1]
    rings = [h for h in register if h.get('source_head') == '0xe0b3' and not h.get('named_cymbal')]
    if not rings:
        return False
    if any(h.get('hat_marks') for h in rings):
        # The same glyph carries explicit hat control in part of this score.
        return True
    if not any(h['instrument']=='open_hat' for h in register):
        return False
    high_crashes = sum(h['instrument']=='crash' and h.get('source_step',0)<-1
                       for b in bars for h in heads(b))
    def alternating(bar):
        lane = [h['source_head'] for h in sorted(heads(bar),key=lambda h:h['tick'])
                if h.get('source_step')==-1 and h.get('source_head') in ('0xe0a9','0xe0b3')]
        return len(lane)>=3 and lane[0]==lane[-1]=='0xe0b3' and '0xe0a9' in lane
    # A frequently used upper crash lane provides an independent kit voice.
    # If rings dominate the crash vocabulary, leave the automatic crash intact.
    if high_crashes>2*len(rings) and sum(alternating(b) for b in bars)>=2:
        for hit in rings:
            hit['instrument']='open_hat'
        return True
    return False


def prepare_questions(bars, questions, mapping, ms4):
    by_id = {q['id']: q for q in questions}
    review_rings = _scan_ring_mapping([b for b in bars if b.get('scan_geometry')])
    if 'x_top' in by_id:
        by_id['x_top']['default'] = mapping['x_top']
        if any(h.get('source_step')==by_id['x_top']['step'] and h.get('source_head')=='0xe0a9'
               and h['instrument'] not in (mapping['x_top'],) for b in bars for h in heads(b)):
            by_id['x_top']['choices']=[*by_id['x_top']['choices'],'as_read']
    previous = []
    for bar in bars:
        notes = heads(bar)
        toms = {h['instrument'] for h in notes if h['instrument'].endswith('_tom')}
        hats = [h for h in notes if h['instrument'] == 'open_hat' and not h.get('hat_marks')]
        if (hats and previous and not any(h['instrument'] in ('open_hat','closed_hat') for h in previous)
                and bar.get('rhythm') and not bar['rhythm'][0]['heads']
                and not bar.get('cymbal_directions') and 'open' not in bar.get('text','').lower()):
            for h in hats:
                h['reentry_scope']=True
            by_id.setdefault('reentry_scope', dict(id='reentry_scope', prompt='하이햇이 한 마디 빠지고 쉼표 뒤 다시 들어오면 어떻게 연주하나요?',
                choices=['persistent','reentry'], default='persistent', answer=None))
        if any(h['instrument'].endswith('_tom') for h in previous):
            for h in notes:
                if h.pop('before_open_text', False):
                    h['after_fill_open_text'] = True
                    by_id.setdefault('fill_open_text_scope', dict(id='fill_open_text_scope',
                        prompt='탐 필인 다음 단락에서 열림 글자보다 앞선 하이햇도 열어 치나요?',
                        choices=['persistent', 'from_text'], default='persistent', answer=None))
        previous=notes
        if len(toms) >= 2 and hats and all(h['tick'] <= max(n['tick'] for n in notes if n['instrument'] in toms) for h in hats):
            for h in hats:
                h['fill_scope'] = True
            by_id.setdefault('fill_scope', dict(id='fill_scope', prompt='탐 필인 마디에서도 앞의 오픈 하이햇 지시를 유지하나요?',
                choices=['persistent','fill'], default='persistent', answer=None))
        for hit in notes:
            code, step = hit.get('source_head'), hit.get('source_step')
            name = hit['instrument']
            if (not ms4 and not bar.get('scan_geometry') and code == '0xe0b3'
                    and step == -1 and hit.get('hat_marks') == ['+']):
                hit.update(marked_ring=True, named_cymbal=True, instrument='closed_hat')
                prompt = '원 안 × 위의 닫힘 표지는 어떤 악기의 타격으로 연주하나요?'
                by_id.setdefault('marked_ring', dict(id='marked_ring', prompt=prompt, step=step, head=code,
                                 choices=['closed_hat','crash','open_hat'], default='closed_hat', answer=None))
                if not any(r.get('question') == 'marked_ring' for r in bar['review']):
                    bar['review'].append(dict(reason=prompt, question='marked_ring'))
                choices = []
            elif name == 'china' and code == '0xe0a9':
                choices, prompt = ['china', 'crash'], '높은 × 머리를 어느 심벌로 연주하나요?'
            elif not ms4 and code == '0xe0b3' and step == -1:
                choices, prompt = ['crash', 'open_hat'], '윗줄 바로 위의 원 안 ×는 어느 악기인가요?'
            elif not ms4 and code == '0xe0a9' and step == 1 and not hit.get('named_cymbal') and name in ('ride','closed_hat'):
                choices, prompt = ['ride', 'closed_hat'], '맨 윗칸의 ×는 라이드인가요, 하이햇인가요?'
            elif not ms4 and code == '0xe0a9' and step == -2 and not hit.get('named_cymbal'):
                choices, prompt = ['ride', 'crash'], '윗줄 위의 ×는 어느 심벌인가요?'
            elif not ms4 and code == '0xe0db' and step == 0:
                choices, prompt = ['closed_hat', 'ride_bell'], '윗줄 마름모는 어느 악기인가요?'
            else:
                choices = []
            if bar.get('scan_geometry') and not hit.get('named_cymbal'):
                if code == '0xe0b3' and step <= -2:
                    choices, prompt = ['crash','splash','china','open_hat'], '윗줄 위의 원 안 ×를 어느 심벌로 연주하나요?'
                elif code == '0xe0a9' and step == -2:
                    choices = [*choices, 'splash']
                elif code == '0xe0a9' and step in (-1,0) and not (
                        'x_top' in by_id and by_id['x_top']['step'] == step):
                    choices, prompt = ['closed_hat','ride'], '이 높이의 ×는 하이햇인가요, 라이드인가요?'
                if choices and code in ('0xe0a9','0xe0b3'):
                    choices = [*choices, 'as_read']
            if choices:
                key = f'kit_{code}_{step}'
                by_id.setdefault(key, dict(id=key, head=code, step=step, prompt=prompt,
                                           choices=choices, default='as_read' if 'as_read' in choices else name if name in choices else choices[0], answer=None))
                if (review_rings and bar.get('scan_geometry') and code=='0xe0b3' and step==-1
                        and applies(by_id[key],hit)):
                    q = by_id[key]
                    q['review_reason'] = '같은 높이의 원 안 ×가 크래시인지 하이햇 개폐 표시인지 원본과 대조해 주세요.'
                    scope = q.setdefault('review_measures', [])
                    if not scope or scope[-1]!=bar['source_measure']:
                        scope.append(bar['source_measure'])
            if applies({'id': 'double_control'}, hit):
                by_id.setdefault('double_control', dict(id='double_control', prompt='한 머리에 ○와 +가 함께 있으면 어떤 상태로 타격하나요?',
                    choices=['closed_hat','open_hat'], default='closed_hat', answer=None))
            if hit.get('small_head') and code == '0xe0a9':
                hit['printed_small_cross'] = True
                by_id.setdefault('cue_cross', dict(id='cue_cross', prompt='작게 인쇄한 ×를 연주 악보에도 작은 머리로 표시할까요?',
                    choices=['cue_size', 'normal_size'], default='cue_size', answer=None))
            if hit.get('shared_drum_accent'):
                by_id.setdefault('drum_accent_scope', dict(id='drum_accent_scope',
                    prompt='둥근 머리 위의 악센트는 같은 기둥의 아래 악기에도 적용하나요?',
                    choices=['whole_chord','upper_head'],default='whole_chord',answer=None))
            if hit.get('shared_accent'):
                by_id.setdefault('accent_scope', dict(id='accent_scope', prompt='원 안 × 위의 악센트는 같은 기둥의 다른 악기에도 적용하나요?',
                    choices=['whole_chord','upper_head'],default='whole_chord',answer=None))
            if hit.get('before_open_text'):
                by_id.setdefault('open_text_scope', dict(id='open_text_scope', prompt='새 단락에서 열림 지시보다 앞에 인쇄된 하이햇도 열어 치나요?',
                    choices=['persistent','from_text'], default='persistent', answer=None))
            if hit.get('silence_scope'):
                by_id.setdefault('silence_scope', dict(id='silence_scope', prompt='두 마디 이상 하이햇이 쉬면 이전 열림 지시를 끝낼까요?',
                    choices=['silence','persistent'], default='silence', answer=None))
            if hit.get('section_scope'):
                by_id.setdefault('section_scope', dict(id='section_scope', prompt='Open Hi-Hat 지시는 어디까지 이어지나요?',
                    choices=['persistent','section'], default='persistent', answer=None))
    # An arrow above the hats can end at a written break or a tom-only fill.
    arrow = False
    marked_fill = False
    for i, bar in enumerate(bars):
        text = bar.get('text', '').lower()
        if 'open' in text or 'close' in text:
            marked_fill = False
            arrow = 'open' in text and '->' in text
            continue
        if not arrow or i == 0:
            continue
        notes = heads(bar)
        prev = bars[i-1]
        following = heads(bars[i+1]) if i+1 < len(bars) else []
        break_before = (prev.get('rhythm') and not prev['rhythm'][-1]['heads']
                        and not any(h['instrument'].endswith('_hat') for h in heads(prev)))
        fill_ahead = (any(h['instrument'].endswith('_tom') for h in notes)
                      and any(h['instrument'].endswith('_tom') for h in following)
                      and not any(h['instrument'].endswith('_hat') for h in following))
        hats = [h for h in notes if h['instrument']=='open_hat' and not h.get('hat_marks')]
        # A written open circle in a tom fill can restart isolated hat control.
        if any(h['instrument'].endswith('_tom') for h in notes) and any(
                '○' in h.get('hat_marks', ()) for h in notes):
            marked_fill = True
        if hats and (break_before or fill_ahead or marked_fill):
            for h in hats:
                h['arrow_break_scope'] = True
            by_id.setdefault('arrow_break_scope', dict(id='arrow_break_scope',
                prompt='쉼표로 끊기거나 탐 필인으로 넘어가면 하이햇 열림 화살표를 끝낼까요?',
                choices=['section','persistent'], default='persistent', answer=None))
    questions[:] = list(by_id.values())
    illustrated = set()
    previous_pulses = set()
    marked_cymbal = any(h.get('source_head') == '0xe0a9' and h.get('hat_marks')
                        for b in bars for h in heads(b))
    for i, bar in enumerate(bars):
        for hit in heads(bar):
            if any(applies(q, hit) for q in questions):
                hit['printed_instrument'] = hit['instrument']
        for review in bar['review']:
            reason = review.get('reason','')
            if '다른 구절과 높이가 다른 ×' in reason and 'x_top' in by_id:
                review['question']='x_top'
            if '차이나·크래시' in reason:
                owner=next((h for h in heads(bar) if h.get('source_xy')==review.get('xy')),None)
                if owner:
                    review['question']=f"kit_{owner['source_head']}_{owner['source_step']}"
            if '같은 음표의 열림·닫힘' in reason and 'double_control' in by_id:
                review['question']='double_control'
            if '단락·필인' in reason and any(h.get('fill_scope') for h in heads(bar)):
                review['question']='fill_scope'
        toms = [h for h in heads(bar) if h['instrument'].endswith('_tom')]
        snares = [h for h in heads(bar) if h['instrument'] == 'snare']
        backbeats = {h['tick'] for h in toms}
        def drum_lanes(neighbor):
            return {h['source_step'] for h in heads(neighbor) if h['instrument']=='snare' or h['instrument'].endswith('_tom')}
        prev_lanes = drum_lanes(bars[i-1]) if i else set()
        next_lanes = drum_lanes(bars[i+1]) if i+1<len(bars) else set()
        lanes = {h['source_step'] for h in toms}
        # Compare the fill to the neighbouring kit: an isolated drum break,
        # a change of pitch across a subdivided snare roll, or a backbeat
        # changing from a unison to a run can obscure the drummer's mapping.
        isolated = not prev_lanes and not next_lanes and (len(lanes)>1 or {4,12} <= backbeats)
        roll = (len(lanes)>1 and prev_lanes == next_lanes == {3}
                and any(row.get('tuplet_count') for row in bar.get('rhythm', [])))
        changing_unison = (not prev_lanes and next_lanes == {3}
                           and bool(backbeats & {h['tick'] for h in snares}))
        spread = len(lanes)>=3 and len(prev_lanes)>=2 and next_lanes=={3}
        pulses = set()
        for q in questions:
            competing = (q.get('head') in ('0xe0db','0xe0a9') and q['id']!='x_top'
                         or q['id']=='x_top' and mapping.get('basis')=='repeated_passage_height')
            # A uniform written kit position needs one score-wide example.
            # Local conflicting height and control evidence retain their own reviews.
            local_notes = [h for h in heads(bar) if applies(q,h)] if competing else []
            # A steady pulse on a different cymbal pitch is a passage-level
            # kit alternative. Isolated accents need only the score example.
            pulse = len({h['tick'] for h in local_notes}) >= 4
            if pulse:
                pulses.add(q['id'])
            inherited_open = (q.get('head') in ('0xe0a9','0xe0db') and
                              any(applies(q,h) and h['instrument'] == 'open_hat' and not h.get('hat_marks')
                                  for h in heads(bar)))
            repeated_pulse = (marked_cymbal or q['id'] != 'x_top') and (pulse or q['id'] in previous_pulses)
            if inherited_open or local_notes and (q['id'] not in illustrated or repeated_pulse):
                illustrated.add(q['id'])
                bar['review'].append(dict(reason=q['prompt'],question=q['id']))
            if q['id'].startswith('tom_') and 'snare' in q['choices'] and any(applies(q,h) for h in heads(bar)):
                q.setdefault('affected_measures', []).append(bar['source_measure'])
                if isolated or roll or changing_unison or spread:
                    bar['review'].append(dict(reason=q['prompt'], question=q['id']))
            if q['id']=='fill_scope' and any(applies(q,h) for h in heads(bar)):
                # Separated hat and tom phrases have a written boundary.
                # A shared attack puts that boundary on both instruments.
                overlap = {h['tick'] for h in heads(bar) if applies(q,h)} & {
                    h['tick'] for h in heads(bar) if h['instrument'].endswith('_tom')}
                if not overlap and q['id'] in illustrated:
                    continue
                illustrated.add(q['id'])
            if q['id'] in ('arrow_break_scope','section_scope','reentry_scope','silence_scope','fill_scope','double_control','open_text_scope','fill_open_text_scope','cue_cross','accent_scope','drum_accent_scope') and any(applies(q,h) for h in heads(bar)):
                bar['review'].append(dict(reason=q['prompt'], question=q['id']))
        if mixed_beam_drums(bar):
            bar['review'].append(dict(reason='혼합 빔 아래 킥과 단독 스네어의 타격 순서를 확인해 주세요'))
        if alternating_cymbal_kicks(bar):
            bar['review'].append(dict(reason='같은 빔의 마름모와 다음 × 아래 킥이 연속으로 인쇄됐는지 확인해 주세요'))
        previous_pulses = pulses

    # Keep the full printed scope in the question panel. Only its first
    # identical prompt needs a bar review. Distinct local reasons stay visible.
    shown = set()
    for bar in bars:
        if 'source_measure' not in bar:
            continue
        for q in questions:
            if any(applies(q, hit) for hit in heads(bar)):
                scope = q.setdefault('affected_measures', [])
                if bar['source_measure'] not in scope:
                    scope.append(bar['source_measure'])
        reviews = []
        for review in bar['review']:
            key = review.get('question')
            # Isolated fills and section boundaries have distinct local evidence.
            uniform_kit = key and (key in ('x_top', 'section_scope', 'double_control', 'fill_scope', 'silence_scope', 'arrow_break_scope', 'accent_scope', 'drum_accent_scope', 'reentry_scope', 'cue_cross', 'fill_open_text_scope') or key.startswith('kit_'))
            if (uniform_kit or key == 'open_text_scope') and key in by_id and review['reason'] == by_id[key]['prompt']:
                # A displaced section heading applies to the same preceding
                # subdivisions. A different boundary deserves its own example.
                example = (key, tuple(h['tick'] for h in heads(bar) if h.get('before_open_text'))
                           if key == 'open_text_scope' else ())
                if example in shown:
                    continue
                shown.add(example)
            reviews.append(review)
        bar['review'] = reviews


def apply_answer(score, question, choice):
    question['answer'] = choice
    for bar in score['bars']:
        for hit in heads(bar):
            if not applies(question, hit):
                continue
            if question['id'] == 'cue_cross':
                hit['small_head'] = choice == 'cue_size'
                continue
            if question['id'] in ('accent_scope','drum_accent_scope'):
                hit['accent']=choice=='whole_chord'
                continue
            base = hit.setdefault('printed_instrument', hit['instrument'])
            instrument = base
            for q in score['questions']:
                value = q.get('answer')
                if value and value!='as_read' and applies(q, hit) and q['id'] not in ('arrow_break_scope','section_scope','reentry_scope','silence_scope','fill_scope','double_control','open_text_scope','fill_open_text_scope','cue_cross','accent_scope','drum_accent_scope'):
                    instrument = 'open_hat' if value == 'closed_hat' and base == 'open_hat' else value
            for q in score['questions']:
                if not q.get('answer') or not applies(q, hit) or instrument not in ('closed_hat','open_hat'):
                    continue
                if q['id'] in ('open_text_scope', 'fill_open_text_scope') and q['answer']=='from_text':
                    instrument='closed_hat'
                elif q['id'] in ('section_scope','arrow_break_scope') and q['answer'] == 'section':
                    instrument = 'closed_hat'
                elif q['id'] == 'reentry_scope' and q['answer'] == 'reentry':
                    instrument = 'closed_hat'
                elif q['id'] == 'silence_scope' and q['answer'] == 'persistent':
                    instrument = 'open_hat'
                elif q['id'] == 'fill_scope' and q['answer'] == 'fill':
                    instrument = 'closed_hat'
                elif q['id'] == 'double_control':
                    instrument = q['answer']
            hit['instrument'] = instrument
        if 'review' in bar:
            bar['review'] = [r for r in bar['review'] if r.get('question') != question['id']]
