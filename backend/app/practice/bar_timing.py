"""Convert written bar lengths and tempos to cumulative ticks and seconds."""
import numpy as np


def bar_timing(notation):
    bars = notation.get('bars')
    if not bars:
        beats, unit = map(int, notation.get('time_signature', '4/4').split('/'))
        bars = [dict(ticks=beats * 16 / unit)] * int(notation['measure_count'])
    lengths = np.array([float(bar['ticks']) for bar in bars])
    bpms = np.array([float(bar.get('bpm') or notation['bpm']) for bar in bars])
    starts = np.concatenate(([0], np.cumsum(lengths)))
    seconds = np.concatenate(([0], np.cumsum(lengths * 15 / bpms)))
    return starts, seconds, lengths, bpms
