"""Build only the original Unix-socket PCM agent; no firmware or credentials."""
import os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];output=ROOT/'build';output.mkdir(exist_ok=True)
env=dict(os.environ,GOOS='linux',GOARCH='arm64',CGO_ENABLED='0')
subprocess.run(['go','build','-trimpath','-ldflags=-s -w','-o',str(output/'voice-agent'),str(ROOT/'station/voice_agent.go')],env=env,check=True)
print('built=build/voice-agent; target=linux/arm64')
