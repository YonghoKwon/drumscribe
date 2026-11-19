"""One-shot F5 confirmation set through both stages, with the original score pair."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import soundfile as sf

from backend.app import runtime
from backend.app.pipeline.audio import decode
from backend.app.pipeline.transcribe import transcribe
from backend.app.practice.file_alignment import align, precise_alignment
from scripts import round_f5_eval as f5

OUT = Path('var/qa/round-f5b')


def two_stages(score, audio, rate):
    result = align(score, audio, rate)
    if result['confident']:
        return result
    with TemporaryDirectory(dir=OUT) as folder:
        source = Path(folder)/'input.wav'
        sf.write(source, audio, rate, subtype='FLOAT')
        performance = transcribe(decode(source, source.with_name('decoded.wav')))
    assert performance['device'] == 'cpu'
    notation = score['notation']
    notation['bars'] = [dict(ticks=16, bpm=notation['bpm']) for _ in range(notation['measure_count'])]
    return precise_alignment(score, performance)


if __name__ == '__main__':
    assert runtime.device() == 'cpu'
    f5.OUT = OUT
    f5.jobs = lambda: sorted((OUT/'api/jobs').glob('*/events.json'))
    f5.align = two_stages
    with (OUT/'holdout.jsonl').open('x', encoding='utf8') as log:
        for seed in range(1000, 1020):
            rows = f5.evaluate(seed)
            if seed < 1010:
                rows.extend(f5.negative(seed))
            for row in rows:
                log.write(json.dumps(row, ensure_ascii=False)+'\n')
            log.flush()
