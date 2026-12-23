"""Write one synthetic ROUND-K1 practice score into an isolated job root (no user media)."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wave

from backend.app.notation.score import write_score

JOB = '0000000000000000000000000000c1c1'


def hits():
    out = []
    def add(bar, step, instrument, velocity=88, **extra):
        out.append(dict(instrument=instrument, tick=(bar - 1) * 16 + step, velocity=velocity, **extra))
    for bar in (1, 5):  # groove: ghost, accent, simultaneous
        for step in range(0, 16, 2):
            add(bar, step, 'closed_hat', 76)
        for step in (0, 8, 10):
            add(bar, step, 'kick', 96)
        for step in (4, 12):
            add(bar, step, 'snare', 116, accent=True)
        for step in (7, 9, 15):
            add(bar, step, 'snare', 30, ghost=True)
    for bar in (2, 6):  # toms and rim
        for step, name in enumerate(['high_tom'] * 3 + ['mid_tom'] * 3 + ['floor_tom'] * 2):
            add(bar, step, name)
        for step in (8, 10, 12, 14):
            add(bar, step, 'side_stick', 80)
            add(bar, step, 'kick')
    for bar in (3, 7):  # open and pedal hat, ride and bell
        for step, name in ((0, 'open_hat'), (4, 'closed_hat'), (6, 'pedal_hat'), (8, 'ride'), (10, 'ride'), (12, 'ride_bell'), (14, 'ride')):
            add(bar, step, name)
        add(bar, 0, 'kick')
    for bar in (4, 8):  # other cymbals, off-grid subtick
        add(bar, 0, 'crash', 115, accent=True)
        add(bar, 0, 'kick')
        add(bar, 4, 'china')
        add(bar, 8, 'splash')
        add(bar, 10, 'snare')
        add(bar, 10, 'high_tom', subtick=1)
        add(bar, 12, 'snare')
        add(bar, 12, 'floor_tom')
        add(bar, 14, 'splash')
    return out


def main(root):
    bpm = 100.0
    events = [dict(e, onset=(e['tick'] + e.get('subtick', 0) / 2) * 15 / bpm) for e in hits()]
    for e in events:
        e['onset'] = e.pop('tick') * 15 / bpm
    target = Path(root).resolve() / 'jobs' / JOB
    target.mkdir(parents=True, exist_ok=True)
    grid = write_score(events, 8 * 240 / bpm, bpm, 0.0, target / 'score.musicxml')
    # Tempo change half way through: bars carry their own BPM.
    grid['bars'] = [dict(ticks=16, bpm=bpm if i < 4 else 132.0) for i in range(8)]
    (target / 'events.json').write_text(json.dumps(dict(events=grid.pop('events'), notation=grid)), encoding='utf-8')
    (target / 'state.json').write_text(json.dumps(dict(id=JOB, status='done', stage='done', progress=1.0, title='K1 합성 시험 악보', mode='drums',
        bpm=bpm, revision=1, created_at='2026-12-23T00:00:00', updated_at='2026-12-23T00:00:00', duration=20.0,
        first_beat=0.0, measure_count=8, omitted_events=0, omitted_by_instrument={}, merged_events=0,
        result=dict(musicxml=f'/api/jobs/{JOB}/score.musicxml', events=f'/api/jobs/{JOB}/events.json'))), encoding='utf-8')
    # Silence: the file-practice take and the transcription screen's recording.
    for path in (Path(root).resolve() / 'silence.wav', target / 'decoded.wav'):
        with wave.open(str(path), 'wb') as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(44100)
            out.writeframes(bytes(2 * 44100 * 20))


if __name__ == '__main__':
    main(sys.argv[1])
