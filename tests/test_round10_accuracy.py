import subprocess
from pathlib import Path
import pytest

@pytest.mark.parametrize('name',['calibration_test.mjs','round10_audio_test.mjs','performance_engine_test.mjs'])
def test_round10_shared_audio(name):
    result=subprocess.run(['node',str(Path('tests')/name)],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr

def test_repeated_substantial_x_passages_keep_question_and_hat_default():
    from backend.app.scores.importer import _score_mapping
    bars=[]
    for step in [-1]*6+[0]*6:
        bars.append(dict(text='',hits=[dict(source_head='0xe0a9',source_step=step,tick=i*2,instrument='closed_hat') for i in range(8)]))
    mapping,questions=_score_mapping(bars)
    assert mapping['x_top']=='closed_hat' and mapping['basis']=='repeated_passage_height'
    assert len(questions)==1 and questions[0]['answer'] is None
    # An explicit ride instruction and a short contrasting section retain
    # their existing ride interpretation without changing old expectations.
    bars[-1]['text']='Ride cymbal';mapping,_=_score_mapping(bars);assert mapping['x_top']=='ride'
