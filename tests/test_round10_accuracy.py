import subprocess
from pathlib import Path
import pytest

@pytest.mark.parametrize('name',['calibration_test.mjs','round10_audio_test.mjs','performance_engine_test.mjs'])
def test_round10_shared_audio(name):
    result=subprocess.run(['node',str(Path('tests')/name)],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
