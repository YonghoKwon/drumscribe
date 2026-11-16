"""Completed confirmation cannot be erased by restarting the tuning workflow."""
import json
import pytest
from scripts import round05_workflow as workflow


@pytest.mark.parametrize('stage',['a','b'])
@pytest.mark.parametrize('state',[dict(confirmation_started=True),dict(public_complete=True),dict(pichailban_evaluation_started=True)])
def test_confirmation_blocks_tuning_before_any_data_or_gpu_work(tmp_path,monkeypatch,stage,state):
    ledger=tmp_path/'ledger.json';ledger.write_text(json.dumps(state),encoding='utf-8')
    before=ledger.read_bytes()
    monkeypatch.setattr(workflow,'LEDGER',ledger)
    def forbidden():
        pytest.fail('Tuning was reached after confirmation')
    monkeypatch.setattr(workflow,'legacy_parity',forbidden)
    monkeypatch.setattr(workflow,'public_selection',forbidden)
    with pytest.raises(RuntimeError,match='Confirmation has started'):
        getattr(workflow,stage)()
    assert ledger.read_bytes()==before
