"""Local-only reference preparation. Copyrighted derivatives never leave var/real.

Usage: python -m evaluation.real prepare cheongrok
The score transcription itself is reviewed and frozen independently of predictions.
"""
import argparse
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('C:/Users/ho270/OneDrive/바탕 화면')
SOURCES = {
    'cheongrok': ('이츠(its)_-_청록_Lv{level}.pdf', "이츠(It's) - 청록 Lv{level}ㅣ드럼커버ㅣDrum coverㅣ쉬운드럼악보.mp4"),
    'shutdown': ('터치드(Touched)_-_Shut_down_Lv{level}.pdf', '터치드(Touched) - Shut down Lv{level}ㅣ드럼커버ㅣDrum coverㅣ쉬운드럼악보.mp4'),
}

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def family(name):
    if name.endswith('_tom'):
        return 'tom'
    if name in ('hat', 'closed_hat', 'open_hat', 'pedal_hat'):
        return 'hat'
    return 'snare' if name == 'side_stick' else name

def grids(reference, events, duration, *, grouped=False):
    """Exact sixteenth sets on the independently frozen reference clock."""
    from backend.app.notation.score import quantize
    selected = set(reference['selected_measures'])
    # ROUND-02 transcribed some hats only at family granularity. Preserve that
    # original scoring contract; never treat an unknown articulation as closed.
    generic_hats = any(e['instrument']=='hat' for b in reference['bars'] for e in b['hits'])
    def individual(name):
        if generic_hats and name in ('closed_hat','open_hat','pedal_hat'):
            return 'hat'
        return 'snare' if name == 'side_stick' else name
    # Apply instrument-specific exclusions before family collapse: an excluded
    # grace high tom must not erase a valid floor tom in the same grouped cell.
    convert = individual
    rr = {(b['number'], e['tick'], convert(e['instrument'])) for b in reference['bars'] for e in b['hits']
          if e.get('tick') is not None and not e.get('exclude_from_grid') and not e.get('uncertain')}
    aligned, _, origin = quantize(events, duration, reference['bpm'], reference['first_downbeat_seconds'])
    pp = {(int((e['grid_tick']+origin)//16)+1, int((e['grid_tick']+origin)%16), convert(e['instrument'])) for e in aligned}
    pp = {e for e in pp if e[0] in selected}
    # Only explicit frozen exclusions are masked, on both sides and for the
    # specified instrument. Never infer exclusions from prediction errors.
    excluded = {(b['number'], e['tick'], convert(e['instrument']))
                for b in reference['bars']
                for e in [*b.get('excluded_grid_positions', []),
                          *(x for x in b['hits'] if x.get('exclude_from_grid') or x.get('uncertain'))]
                if e.get('tick') is not None}
    rr -= excluded
    pp -= excluded
    # Preserve ROUND-02's already frozen non-metric grace policy for Shut down.
    if reference.get('song') != 'cheongrok':
        grace = {b['number'] for b in reference['bars'] if b.get('uncertain')}
        pp = {x for x in pp if not (x[0] in grace and x[1] in (3, 11) and x[2] == 'snare')}
    if grouped:
        rr = {(bar,tick,family(name)) for bar,tick,name in rr}
        pp = {(bar,tick,family(name)) for bar,tick,name in pp}
    return rr, pp

def set_score(rr, pp):
    tp, fp, fn = len(rr & pp), len(pp - rr), len(rr - pp)
    return dict(tp=tp, fp=fp, fn=fn, reference=len(rr), f1=2*tp/(2*tp+fp+fn) if rr or pp else None)

def errors(rr, pp):
    """Disjoint diagnostic attribution, without changing the exact grid score.

    Concurrent residual labels pair lexically; this is a diagnostic association,
    not proof that one acoustic event caused another. No tolerance affects F1.
    """
    missing, extra = set(rr-pp), set(pp-rr)
    confusion = Counter()
    for r in sorted(missing):
        candidates = sorted(p for p in extra if p[:2] == r[:2])
        if candidates:
            p = candidates[0]
            missing.remove(r); extra.remove(p)
            confusion[r[2]+'->'+p[2]] += 1
    shifted = Counter()
    for r in sorted(missing):
        candidates = sorted(p for p in extra if p[2] == r[2] and abs((p[0]-r[0])*16+p[1]-r[1]) == 1)
        if candidates:
            p = candidates[0]
            missing.remove(r); extra.remove(p)
            shifted[str((p[0]-r[0])*16+p[1]-r[1])] += 1
    return dict(exact_tp=len(rr & pp), missed=len(missing), false_positive=len(extra),
                misclassified=sum(confusion.values()), confusion=dict(confusion),
                one_tick_shift=sum(shifted.values()), shift_direction=dict(shifted),
                raw_fn=len(rr-pp), raw_fp=len(pp-rr))

def assess(reference, raw, beat=None, notation=None):
    rr, pp = grids(reference, raw['events'], raw['duration'])
    gr, gp = grids(reference, raw['events'], raw['duration'], grouped=True)
    names = ('kick','snare','hat','open_hat','closed_hat','pedal_hat','crash','ride','high_tom','mid_tom','floor_tom','tom')
    metrics = {}
    for name in names:
        r, p = (gr, gp) if name in ('hat','tom') else (rr, pp)
        metrics[name] = set_score({x for x in r if x[2] == name}, {x for x in p if x[2] == name})
    fills = {b['number'] for b in reference['bars'] if b.get('fill', b['number'] in reference.get('fill_measures', []))}
    partitions = {}
    for label, bars in [('fill', fills), ('ordinary', set(reference['selected_measures'])-fills)]:
        r, p = {x for x in rr if x[0] in bars}, {x for x in pp if x[0] in bars}
        partitions[label] = dict(measures=len(bars), micro=set_score(r,p), errors=errors(r,p))
    result = dict(grid_f1=metrics, all_micro=set_score(rr,pp), partitions=partitions, errors=errors(rr,pp))
    if beat is not None:
        result.update(tempo=beat['bpm'], tempo_error_percent=100*(beat['bpm']/reference['bpm']-1),
                      first_downbeat_error_seconds=abs(beat['first_beat']-reference['first_downbeat_seconds']),
                      sixteenth_seconds=60/reference['bpm']/4)
    if notation is not None:
        result.update(measure_count=notation['measure_count'], measure_delta=notation['measure_count']-reference['performance_measures'])
    return result

def baseline(song):
    """Main product unchanged, isolated local jobs; serialized GPU inference."""
    from backend.app.jobs import service
    from backend.app.pipeline.transcribe import transcribe
    out = ROOT/'var/real'/song
    service.JOBS = out/'baseline-api/jobs'; service.JOBS.mkdir(parents=True, exist_ok=True)
    service.UPLOADS = out/'baseline-api/uploads'; service.UPLOADS.mkdir(parents=True, exist_ok=True)
    rows = []
    for level in (1,2):
        dest = out/f'lv{level}/baseline'; dest.mkdir(exist_ok=True)
        source = out/f'lv{level}.wav'
        if not (dest/'result.json').exists():
            job_id, _ = service.create('auto', '.wav')
            service.process(job_id, source)
            target = service.folder(job_id)
            state = service.read(job_id)
            if state['status'] != 'done':
                raise RuntimeError(state)
            import shutil
            shutil.copyfile(target/'score.musicxml', dest/'score.musicxml')
            write(dest/'result.json', dict(base='2fe58a5',source_sha256=digest(source), state=state,
                  raw=read(target/'raw.json'), beat=state['beat_analysis'], notation=read(target/'events.json')['notation']))
        data = read(dest/'result.json')
        reference = read(out/f'lv{level}.reference.json')
        metrics = assess(reference, data['raw'], data['beat'], data['notation'])
        mix_path = dest/'unseparated.json'
        if not mix_path.exists():
            write(mix_path, transcribe(source))
        metrics['unseparated'] = assess(reference, read(mix_path))
        rows.append(dict(level=level, **metrics))
        write(out/'baseline-metrics.json', rows)
        print(song, level, 'baseline', {k:metrics[k] for k in ('tempo','measure_count','all_micro')}, flush=True)

def prepare(song):
    import fitz
    from backend.app import runtime
    out = ROOT / 'var/real' / song
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for level in (1, 2):
        dest = out / f'lv{level}'
        dest.mkdir(exist_ok=True)
        pdf_path = BASE / '드럼 악보/악보_열드럼' / SOURCES[song][0].format(level=level)
        with fitz.open(pdf_path) as pdf:
            for i, page in enumerate(pdf):
                page.get_pixmap(matrix=fitz.Matrix(2, 2)).save(dest / f'page-{i+1}.png')
                (dest / f'page-{i+1}.txt').write_text(page.get_text(), encoding='utf-8')
            records.append(dict(level=level, kind='pdf', path=str(pdf_path), sha256=digest(pdf_path), pages=len(pdf)))
        video = BASE / '드럼 영상/합주용 영상' / SOURCES[song][1].format(level=level)
        probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'quiet', '-show_format', '-show_streams', '-of', 'json', str(video)]))
        write(out / f'lv{level}.probe.json', probe)
        records.append(dict(level=level, kind='video', path=str(video), sha256=digest(video), duration=float(probe['format']['duration'])))
        wav = out / f'lv{level}.wav'
        if not wav.exists():
            subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vn', '-ac', '2', '-ar', '44100', str(wav)], check=True)
        for t in (0, 5, 10, 30, 60, 120, 180, 210):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', str(video), '-frames:v', '1', str(dest / f'video-{t}.png')], check=True)
    write(out / 'sources.json', records)
    print(json.dumps(records, ensure_ascii=False))

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['prepare','baseline'])
    p.add_argument('song', choices=list(SOURCES))
    a = p.parse_args()
    globals()[a.action](a.song)
