import subprocess
from pathlib import Path

def test_round12_causal_display():
    result=subprocess.run(['node',str(Path('tests/round12_timing_test.mjs'))],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
