import torch
from backend.app.pipeline.candidates import hybrid_events, weak_events, overlap_events


def test_hybrid_replaces_only_basic_families_and_uses_nearby_subclass():
    main=[{'onset':1.,'instrument':'open_hat'}, {'onset':2.,'instrument':'ride'},
          {'onset':3.,'instrument':'kick'}]
    peaks=[{'onset':1.04,'instrument':'closed_hat'}, {'onset':4.,'instrument':'snare'}]
    result=hybrid_events(main,peaks)
    assert result==[{'onset':1.04,'instrument':'open_hat'}, {'onset':2.,'instrument':'ride'},
                    {'onset':4.,'instrument':'snare'}]
    assert peaks[0]['instrument']=='closed_hat'


def test_weak_pass_never_amplifies_silence_or_near_zero_noise():
    class NeverCalled:
        def _transcribe_waveform(self,*_):raise AssertionError('silence must not invoke second model pass')
    assert weak_events(NeverCalled(),torch.zeros((1,100)),.01,[])==[]
    assert weak_events(NeverCalled(),torch.full((1,100),1e-12),.01,[])==[]


def test_short_clip_overlap_keeps_original_raw_onsets():
    class Model:input_sec=2.56
    events=[{'onset':.123,'instrument':'kick'}]
    assert overlap_events(Model(),torch.zeros((1,100)),.5,events)==events


def test_secondary_onset_pass_cannot_invent_open_hat_articulation():
    from backend.app.pipeline.candidates import weak_onsets_only
    original=[{'onset':1.,'instrument':'open_hat','model_pitch':44}]
    weak=original+[{'onset':2.,'instrument':'open_hat','model_pitch':44},
                   {'onset':3.,'instrument':'kick','model_pitch':35}]
    result=weak_onsets_only(original,weak)
    assert [e['instrument'] for e in result]==['open_hat','closed_hat','kick']
    assert [e['onset'] for e in result]==[1.,2.,3.]
    assert result[1]['model_pitch']==44
    assert weak[1]['instrument']=='open_hat'
