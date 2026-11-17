from pathlib import Path
import subprocess

def test_round08_streaming_engine():
    result=subprocess.run(['node','tests/round08_live_test.mjs'],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
