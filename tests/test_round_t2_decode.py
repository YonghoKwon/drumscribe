"""CPU comparisons against the pinned vendor sampler on short public E-GMD audio."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest
import soundfile as sf
import torch

from backend.app import runtime
from backend.app.pipeline import adt_decode
from backend.app.pipeline.transcribe import model, normalize_peak
from required_assets import require_transcriber


@pytest.fixture(scope='module')
def public_audio():
    require_transcriber()
    manifest = json.loads((runtime.ROOT / 'evaluation/datasets/drums_only.json').read_bytes())
    audio = Path(manifest['tracks'][0]['audio'])
    source = next((base / audio for base in (runtime.ROOT, runtime.ROOT.parent / 'drumscribe')
                   if (base / audio).is_file()), None)
    if source is None:
        pytest.skip('Public E-GMD fixture unavailable')
    threads = torch.get_num_threads()
    torch.set_num_threads(2)
    with patch.dict('os.environ', CUDA_VISIBLE_DEVICES=''):
        helper = model()
        assert helper.device.type == 'cpu'
        with sf.SoundFile(source) as f:
            data = f.read(3 * f.samplerate, dtype='float32', always_2d=True)
            wave = helper._prepare_waveform(torch.from_numpy(data.mean(1)), f.samplerate)
        try:
            yield helper, normalize_peak(wave)[0]
        finally:
            torch.set_num_threads(threads)


def test_native_tokens_and_staggered_eos(public_audio):
    from adt_transcriber import _chunk_audio
    helper, wave = public_audio
    src = torch.cat([x for _, x in _chunk_audio(wave, helper.chunk_samples)])
    bos, eos = helper.tokenizer.BOS_token, helper.tokenizer.EOS_token
    with torch.inference_mode():
        for limit in (1, 5, 100):
            reference = helper.model.sample(src, None, None, limit, bos, eos)
            result = adt_decode.sample(helper.model, src, limit, bos, eos)
            assert torch.equal(reference, result)
    ends = [(row == eos).nonzero().flatten().tolist() for row in reference]
    assert all(ends) and len({indices[0] for indices in ends}) > 1


def test_joint_sources_match_independent_decoding(public_audio):
    helper, wave = public_audio
    waves = {'base': wave, 'shift': wave[:, helper.chunk_samples // 2:],
             'weak': wave.sign() * wave.abs().sqrt()}
    original = helper.tokenizer.decode

    def capture(log):
        def decode(row):
            tokens = row.tolist()
            eos = helper.tokenizer.EOS_token
            log.append(tokens[:tokens.index(eos)+1] if eos in tokens else tokens)
            return original(row)
        return decode

    baseline_tokens, batched_tokens = [], []
    with patch.object(helper.tokenizer, 'decode', capture(baseline_tokens)):
        reference = {name: helper._transcribe_waveform(w, max_length=64) for name, w in waves.items()}
    with patch.dict(helper.cfg['inference'], max_length=64), patch.object(
            helper.tokenizer, 'decode', capture(batched_tokens)):
        actual = adt_decode.decode_sources(helper, waves, 5)
    assert baseline_tokens == batched_tokens
    for name in waves:
        assert torch.equal(actual[name], reference[name])


def test_oom_retries_unconsumed_chunks_on_cpu(public_audio):
    from types import SimpleNamespace
    from unittest.mock import Mock
    import numpy as np

    helper, wave = public_audio
    # Emulate the exception and device tag without touching a GPU.
    stub = SimpleNamespace(device=torch.device('cuda'), chunk_samples=helper.chunk_samples,
                           sample_rate=helper.sample_rate, tokenizer=helper.tokenizer)
    waves = {'first': wave, 'second': wave}
    seen = []

    def submit(_, batch):
        seen.append([(key, offset) for key, offset, _ in batch])
        if len(batch) > 2:
            raise torch.cuda.OutOfMemoryError('injected')
        return np.full((len(batch), 1), helper.tokenizer.EOS_token)

    release = Mock()
    with patch.object(adt_decode, '_sample_batch', submit), patch.object(torch.cuda, 'empty_cache', release):
        result = adt_decode.decode_sources(stub, waves, 4)
    release.assert_called_once()
    assert seen[0] == seen[1] + seen[2]
    assert list(result) == list(waves) and all(t.shape == (0, 4) for t in result.values())
