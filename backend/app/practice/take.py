"""One recording against the chosen settings and score: what both editions of the tempo check show."""
from backend.app.practice import score_take, tempo


def analyse(audio, sr, options, score=None):
    """`score` is (score, title, revision) when one was chosen; options as `beat_routes` takes them."""
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    events = tempo.detect(audio, sr)
    count_in = None if options['count_in'] == 'auto' else options['count_in']
    keys = ('target', 'beats_per_bar', 'beat_factor', 'near_target')
    settings = {key: options[key] for key in keys}
    if score:
        data, title, revision = score
        result = score_take.analyze(audio, sr, events, data, title=title, count_in=count_in,
                                    start_bar=options.get('start_bar'), **settings)
        # Which score, as it was: the result screen and the log draw it only while it is still that one.
        result['score'].update(score_id=options['score_id'], score_revision=revision)
    else:
        result = tempo.analyze_events(events, len(audio) / sr, count_in=count_in, **settings)
        result['score'] = None
    # Whether leading hi-hats exist that could be read either way.
    ordered = sorted(events, key=lambda e: e['time'])
    result['can_count'] = bool(result['count_in']['count'] or tempo.split_lead_in(ordered, 'count')[1])
    result.pop('onsets', None)
    result['with_band'] = bool(options.get('with_band'))
    return result
