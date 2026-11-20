"""Fixed-threshold ROUND-02 inference candidates; no training or reference access."""
from functools import lru_cache
from pathlib import Path
import hashlib
import sys
from backend.app import runtime
from backend.app.notation.instruments import ADT_PITCH, BASIC

ADTOF_THRESHOLDS = [.22, .24, .32, .22, .30]
ADTOF_WEIGHTS_SHA256 = '1bc986e596ec47ba0b44916f87cd4a39f0b2bec23596df3fb5d0e87749217320'


def restore_details(primary, weak, *, hats=True):
    """Keep weak basic detections, use the original pass for kit details.

    This restores detail evidence lost by chunk ownership without inventing
    attacks. Nearby original hat articulation wins; new weak hits keep theirs.
    """
    result=[dict(e) for e in primary if e['instrument'] not in BASIC]
    for e in weak:
        family=BASIC.get(e['instrument'])
        if family is None: continue
        item=dict(e)
        if hats and family=='hat':
            nearby=[p for p in primary if BASIC.get(p['instrument'])=='hat' and abs(p['onset']-e['onset'])<=.05]
            if nearby:
                item['instrument']=min(nearby,key=lambda p:abs(p['onset']-e['onset']))['instrument']
        result.append(item)
    return sorted(result,key=lambda e:(e['onset'],e['instrument']))


def weak_onsets_only(overlap, weak):
    """Compression contributes basic onsets, never unsupported hat openness."""
    result=[]
    for e in weak:
        item=dict(e)
        if BASIC.get(e['instrument'])=='hat' and not any(
                BASIC.get(p['instrument'])=='hat' and abs(p['onset']-e['onset'])<=.05 for p in overlap):
            item['instrument']='closed_hat'
        result.append(item)
    return result


def prepared(path):
    import soundfile as sf
    import torch
    from backend.app.pipeline.transcribe import model, normalize_peak
    samples,sr=sf.read(path,dtype='float32',always_2d=True)
    transcriber=model()
    wave=transcriber._prepare_waveform(torch.from_numpy(samples.mean(1)),sr)
    return transcriber, normalize_peak(wave)[0], len(samples)/sr


def decoded(transcriber, wave, duration, shift=0.):
    return note_events(transcriber._transcribe_waveform(wave), duration, shift)


def note_events(notes, duration, shift=0.):
    rows = notes.cpu().tolist()
    return [{'onset':float(onset+shift),'offset':float(offset+shift),
             'instrument':ADT_PITCH.get(int(pitch),'unsupported'),
             'model_pitch':int(pitch),'velocity':int(velocity)}
            for onset,offset,pitch,velocity in rows if 0 <= onset+shift < duration]


def overlap_events(transcriber, wave, duration, baseline, *, shifted=None):
    shift=transcriber.input_sec/2
    if duration <= shift:
        return list(baseline)
    if shifted is None:
        shifted=decoded(transcriber,wave[:,int(shift*transcriber.sample_rate):],duration,shift)
    quarter=transcriber.input_sec/4
    def owns_original(t):
        return t < shift or quarter <= t%transcriber.input_sec < 3*quarter
    return sorted([e for e in baseline if owns_original(e['onset'])]+
                  [e for e in shifted if not owns_original(e['onset'])],key=lambda e:(e['onset'],e['instrument']))


def _flux_peaks(wave, sample_rate):
    import numpy as np
    from scipy.signal import find_peaks
    hop=max(1,int(sample_rate/100))
    mono=wave.detach().cpu().numpy().reshape(-1)
    frames=np.pad(mono,(0,(-len(mono))%hop)).reshape(-1,hop)
    envelope=np.sqrt(np.mean(frames**2,axis=1))
    flux=np.maximum(0,np.diff(envelope,prepend=0))
    positive=flux[flux>0]
    return find_peaks(flux,distance=2,prominence=float(np.median(positive)*.5) if len(positive) else 1.)[0]/100


def quiet_prefix(wave, sample_rate):
    # Compare one-second peaks against a typical loud second. A lone accent
    # should not make the rest of the song look like a low-level introduction.
    import numpy as np
    mono = wave.detach().cpu().numpy().reshape(-1)
    seconds = len(mono) // sample_rate
    if seconds < 5:
        return 0
    peaks = np.max(np.abs(mono[:seconds * sample_rate].reshape(seconds, sample_rate)), axis=1)
    typical = np.quantile(peaks, .75)
    loud = np.flatnonzero(peaks > .25 * typical)
    if not len(loud) or loud[0] < 4:
        return 0
    end = int(loud[0])
    # Silence and a single count-in do not justify another model pass.
    if np.count_nonzero(peaks[:end] >= max(1e-5, typical / 100)) < 3:
        return 0
    return end


def recover_quiet_intro(transcriber, wave, events):
    end = quiet_prefix(wave, transcriber.sample_rate)
    if not end:
        return events
    intro = wave[:, :end * transcriber.sample_rate]
    peaks = _flux_peaks(intro, transcriber.sample_rate)
    if len(peaks) < 4:
        return events
    gain = min(16., 1. / float(intro.abs().max()))
    candidates = decoded(transcriber, intro * gain, end)
    return _merge_flux_confirmed(events, candidates, peaks)


def _merge_flux_confirmed(primary, candidates, peaks):
    import numpy as np
    result = list(primary)
    for hit in candidates:
        family = BASIC.get(hit['instrument'])
        if family is None or not len(peaks) or np.min(abs(peaks - hit['onset'])) > .03:
            continue
        if any(BASIC.get(e['instrument']) == family and abs(e['onset'] - hit['onset']) <= .05
               for e in result):
            continue
        result.append(hit)
    return sorted(result, key=lambda e: (e['onset'], e['instrument']))


def compressed_wave(wave):
    from backend.app.pipeline.transcribe import PREPROCESSING
    if not wave.numel() or float(wave.abs().max()) < PREPROCESSING['minimum_peak']:
        return None
    # Compression is a separate candidate. Model and all detector thresholds
    # stay fixed, and original onset/velocity data is never filtered for gates.
    return wave.sign()*wave.abs().sqrt()


def weak_events(transcriber, wave, duration, primary, *, secondary=None):
    if secondary is None:
        compressed = compressed_wave(wave)
        if compressed is None:
            return list(primary)
        secondary = decoded(transcriber, compressed, duration)
    peaks = _flux_peaks(wave, transcriber.sample_rate)
    return _merge_flux_confirmed(primary, secondary, peaks)


@lru_cache(maxsize=1)
def adtof_model():
    source=runtime.VAR/'models/adtof-pytorch/src'
    weights=source/'adtof_pytorch/data/adtof_frame_rnn_pytorch_weights.pth'
    if not weights.is_file() or hashlib.sha256(weights.read_bytes()).hexdigest()!=ADTOF_WEIGHTS_SHA256:
        raise RuntimeError('Pinned ADTOF weights missing or hash mismatch; disable adtof_enabled to use ADT only')
    sys.path.insert(0,str(source))
    from adtof_pytorch import create_frame_rnn_model, calculate_n_bins, load_pytorch_weights
    model=create_frame_rnn_model(calculate_n_bins())
    return load_pytorch_weights(model,str(weights),strict=True).to(runtime.device()).eval()


def adtof_events(path):
    import torch
    model=adtof_model()
    from adtof_pytorch import load_audio_for_model, PeakPicker, LABELS_5
    with torch.inference_mode():
        activation=model(load_audio_for_model(str(path)).to(runtime.device())).cpu().numpy()
    peaks=PeakPicker(thresholds=ADTOF_THRESHOLDS,fps=100).pick(activation,labels=LABELS_5)[0]
    mapping={35:'kick',38:'snare',47:'mid_tom',42:'closed_hat',49:'crash'}
    return [{'onset':float(t),'instrument':mapping[p],'velocity':100,'model_pitch':p}
            for p,times in peaks.items() for t in times]


def hybrid_events(primary, adtof):
    result=[e for e in primary if e['instrument'] not in BASIC]
    for e in adtof:
        family=BASIC.get(e['instrument'])
        if family not in ('kick','snare','hat'):
            continue
        options=[p for p in primary if BASIC.get(p['instrument'])==family and abs(p['onset']-e['onset']) <= .05]
        nearest=min(options,key=lambda p:abs(p['onset']-e['onset'])) if options else None
        result.append({**e,'instrument':nearest['instrument'] if nearest else {'kick':'kick','snare':'snare','hat':'closed_hat'}[family]})
    return sorted(result,key=lambda e:(e['onset'],e['instrument']))
