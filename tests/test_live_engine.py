"""The browser's exact pure module is tested in Node, no reimplementation."""
from pathlib import Path
import subprocess


def test_shared_javascript_detector_and_follower():
    root=Path(__file__).resolve().parents[1]
    result=subprocess.run(['node','tests/live_engine_test.mjs'],cwd=root,capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stdout+result.stderr
