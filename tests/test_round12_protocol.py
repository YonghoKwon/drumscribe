import numpy as np
import pytest

def test_confirmation_seed_cannot_be_generated_before_exclusive_ledger(tmp_path,monkeypatch):
    from scripts import round12_synthetic as generator
    monkeypatch.setattr(generator,'OUT',tmp_path)
    with pytest.raises(FileNotFoundError):generator.generate(121001,44100)

def test_independent_waveform_start_does_not_use_detector_output():
    from scripts.round12_signal import sound_starts
    sr=48000;pcm=np.zeros(sr,dtype='float32');at=round(.514*sr)
    t=np.arange(round(.04*sr))/sr;pcm[at:at+len(t)]=np.sin(2*np.pi*180*t)*np.exp(-t*70)
    starts,unresolved=sound_starts(pcm,sr,[.5])
    assert unresolved==0 and abs(starts[0]-.514)<=.003
    silence,count=sound_starts(np.zeros(sr,dtype='float32'),sr,[.5]);assert silence==[.5] and count==1
