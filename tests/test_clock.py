from copy import deepcopy
import numpy as np
from evaluation.clock import correlate,overlay


def reference(bpm=120.):
    return dict(bpm=bpm,first_downbeat_seconds=1.,selected_measures=[1,2],bars=[
        dict(number=b,hits=[dict(tick=t,instrument=n) for t,n in [(0,'kick'),(4,'snare'),(8,'kick'),(12,'snare')]]) for b in (1,2)])


def test_clock_uses_only_acoustic_energy_and_changes_only_clock():
    ref=reference();original=deepcopy(ref);t=np.arange(0,7,.001)
    from evaluation.clock import template
    energy={family:sum(np.exp(-.5*((t-(at+.153))/.008)**2) for at in template(ref,family)) for family in ('kick','snare')}
    correction=correlate(ref,t,energy)
    assert abs(correction['best_offset_seconds']-.153)<.0011
    corrected=overlay(ref,correction)
    assert corrected['bars']==ref['bars'] and ref==original
    assert corrected['first_downbeat_seconds']>ref['first_downbeat_seconds']


def test_sub_half_sixteenth_peak_keeps_original_clock_and_search_is_bounded():
    from evaluation.clock import template
    ref=reference();t=np.arange(0,7,.001)
    energy={family:sum(np.exp(-.5*((t-(at+.02))/.008)**2) for at in template(ref,family)) for family in ('kick','snare')}
    result=correlate(ref,t,energy)
    assert abs(result['best_offset_seconds']-.02)<.0011
    assert result['applied_offset_seconds']==0.
    assert len(result['curve'])==501
    assert min(x['offset_seconds'] for x in result['curve'])==-.25
    assert max(x['offset_seconds'] for x in result['curve'])==.25
