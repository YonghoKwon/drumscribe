import copy
import pytest
from training.common import ROOT, read
from training.input_guard import validate_inputs


def test_training_guard_checks_membership_and_rejects_user_or_eval_input():
    source = read(ROOT/'training/manifest.json')
    assert validate_inputs(source)['evaluation_overlap'] == 0
    for field, value in [('audio','var/real/forbidden.wav'), ('performance',source['excluded_performances'][0]), ('partition','validation')]:
        altered = copy.deepcopy(source)
        altered['tracks'][0][field] = value
        with pytest.raises(RuntimeError):
            validate_inputs(altered)
    altered = copy.deepcopy(source)
    altered['tracks'].append(altered['tracks'][0])
    with pytest.raises(RuntimeError, match='duplicate'):
        validate_inputs(altered)
