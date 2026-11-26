"""Apply the integration to an explicit clean v0.7.7 source checkout."""
import argparse,shutil,subprocess
from pathlib import Path
from chatgpt_hook_patch import apply as hook
from voice_gate_patch import apply as music_gate
BASE='3bd066221850231e9acad50f0ea63fc7cda6d0eb'
HERE=Path(__file__).resolve().parent
def main():
 p=argparse.ArgumentParser();p.add_argument('checkout',type=Path);args=p.parse_args();checkout=args.checkout.resolve()
 head=subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD'],text=True).strip()
 expected=subprocess.check_output(['git','-C',str(checkout),'rev-parse',BASE+'^{commit}'],text=True).strip()
 if head!=expected:raise SystemExit('Expected the pinned ytm-alice v0.7.7 commit')
 if subprocess.run(['git','-C',str(checkout),'diff','--quiet']).returncode or subprocess.run(['git','-C',str(checkout),'diff','--cached','--quiet']).returncode:raise SystemExit('Checkout must be clean; preserve your changes first')
 source=checkout/'source'
 for name in ('chatgpt_voice.go','gpt_voice_test.go','media_relay.go','explicit_youtube_test.go'):
  if (source/name).exists():raise SystemExit('An integration file already exists: '+name)
 hook(source);music_gate(source)
 for name in ('chatgpt_voice.go','gpt_voice_test.go','media_relay.go'):shutil.copyfile(HERE/name,source/name)
 subprocess.run(['git','-C',str(source),'apply','-p2',str(HERE/'media-relay.patch')],check=True)
 print('Applied. Run go test and build the ARM64 player as described in docs/SETUP.md.')
if __name__=='__main__':main()
