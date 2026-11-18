"""Document-wide choices that preserve the printed engraving."""

def heads(bar):
    return [*bar['hits'], *bar.get('tie_continuations', [])]


def applies(question, hit):
    if question['id'] == 'reentry_scope':
        return hit.get('reentry_scope',False)
    if question['id'] == 'silence_scope':
        return hit.get('silence_scope',False)
    if question['id'] == 'fill_scope':
        return hit.get('fill_scope',False)
    if question['id'] == 'section_scope':
        return hit.get('section_scope', False)
    if question['id'] == 'double_control':
        return set(hit.get('hat_marks', ())) == {'+', '○'} and hit.get('printed_instrument',hit['instrument']) in ('closed_hat', 'open_hat')
    return (hit.get('source_step') == question.get('step') and
            hit.get('source_head') in question.get('heads', [question.get('head')]))


def prepare_questions(bars, questions, mapping, ms4):
    by_id = {q['id']: q for q in questions}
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
        previous=notes
        if len(toms) >= 2 and hats and all(h['tick'] <= max(n['tick'] for n in notes if n['instrument'] in toms) for h in hats):
            for h in hats:
                h['fill_scope'] = True
            by_id.setdefault('fill_scope', dict(id='fill_scope', prompt='탐 필인 마디에서도 앞의 오픈 하이햇 지시를 유지하나요?',
                choices=['persistent','fill'], default='persistent', answer=None))
        for hit in notes:
            code, step = hit.get('source_head'), hit.get('source_step')
            name = hit['instrument']
            if name == 'china' and code == '0xe0a9':
                choices, prompt = ['china', 'crash'], '높은 × 머리를 어느 심벌로 연주하나요?'
            elif not ms4 and code == '0xe0b3' and step == -1:
                choices, prompt = ['crash', 'open_hat'], '윗줄 바로 위의 원 안 ×는 어느 악기인가요?'
            elif not ms4 and code == '0xe0a9' and step == -2:
                choices, prompt = ['ride', 'crash'], '윗줄 위의 ×는 어느 심벌인가요?'
            elif not ms4 and code == '0xe0db' and step == 0:
                choices, prompt = ['closed_hat', 'ride_bell'], '윗줄 마름모는 어느 악기인가요?'
            else:
                choices = []
            if choices:
                key = f'kit_{code}_{step}'
                by_id.setdefault(key, dict(id=key, head=code, step=step, prompt=prompt,
                                           choices=choices, default=name if name in choices else choices[0], answer=None))
            if applies({'id': 'double_control'}, hit):
                by_id.setdefault('double_control', dict(id='double_control', prompt='한 머리에 ○와 +가 함께 있으면 어떤 상태로 타격하나요?',
                    choices=['closed_hat','open_hat'], default='closed_hat', answer=None))
            if hit.get('silence_scope'):
                by_id.setdefault('silence_scope', dict(id='silence_scope', prompt='두 마디 이상 하이햇이 쉬면 이전 열림 지시를 끝낼까요?',
                    choices=['silence','persistent'], default='silence', answer=None))
            if hit.get('section_scope'):
                by_id.setdefault('section_scope', dict(id='section_scope', prompt='Open Hi-Hat 지시는 어디까지 이어지나요?',
                    choices=['persistent','section'], default='persistent', answer=None))
    questions[:] = list(by_id.values())
    for bar in bars:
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
        for q in questions:
            if q['id'] in ('section_scope','reentry_scope','silence_scope','fill_scope','double_control') and any(applies(q,h) for h in heads(bar)):
                bar['review'].append(dict(reason=q['prompt'], question=q['id']))


def apply_answer(score, question, choice):
    question['answer'] = choice
    for bar in score['bars']:
        for hit in heads(bar):
            if not applies(question, hit):
                continue
            base = hit.setdefault('printed_instrument', hit['instrument'])
            instrument = base
            for q in score['questions']:
                value = q.get('answer')
                if value and value!='as_read' and applies(q, hit) and q['id'] not in ('section_scope','reentry_scope','silence_scope','fill_scope','double_control'):
                    instrument = 'open_hat' if value == 'closed_hat' and base == 'open_hat' else value
            for q in score['questions']:
                if not q.get('answer') or not applies(q, hit) or instrument not in ('closed_hat','open_hat'):
                    continue
                if q['id'] == 'section_scope' and q['answer'] == 'section':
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
