import argparse
import json
from pathlib import Path
from backend.app.pipeline.transcribe import transcribe

parser = argparse.ArgumentParser(description='WAV to raw drum onset event JSON')
parser.add_argument('wav', type=Path)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(transcribe(args.wav), indent=2)+'\n', encoding='utf-8')
