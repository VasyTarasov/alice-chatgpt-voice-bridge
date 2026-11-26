"""Stage a profile for the verified Mini 2 firmware; activation is separate."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'runtime'))
from server import STATIONS,ssh,ssh_base

def upload(station,name,data,mode):
 digest=hashlib.sha256(data).hexdigest();target='/data/opt/codex-voice/'+name
 command=f'cat > {target}.new && test $(sha256sum {target}.new | cut -d " " -f 1) = {digest} && chmod {mode} {target}.new && mv {target}.new {target}'
 r=subprocess.run(ssh_base(station)+[command],input=data,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=45)
 if r.returncode:raise RuntimeError('Upload failed: '+name)

def main():
 parser=argparse.ArgumentParser();parser.add_argument('station',choices=['1','2']);parser.add_argument('--vqe-tap',required=True,type=Path)
 args=parser.parse_args();station=STATIONS[args.station]
 tap=args.vqe_tap.read_bytes();agent=(ROOT/'build/voice-agent').read_bytes()
 if tap[:5]!=b'\x7fELF\x01' or tap[18:20]!=b'\x28\x00':raise SystemExit('VQE tap must be ARM32 ELF')
 if agent[:5]!=b'\x7fELF\x02' or agent[18:20]!=b'\xb7\x00':raise SystemExit('Agent must be ARM64 ELF')
 command=r'''set -eu
test "$(id -u)" = 0
tr '\000' '\n' < /proc/device-tree/compatible | grep -qx 'yandex,station-mini2'
test "$(cat /system/vendor/quasar/version_full)" = 0.369.1.46.4778262943.20261013.299
test "$(sha256sum /system/vendor/quasar/libs/libyandex_evil.so | cut -d ' ' -f 1)" = fa7ad1544fe9ddfccedcf15acc031768345b0b8c7333bc1c0b47bc476dd4152f
for p in $(pidof quasar_launcher2); do
 if tr '\000' ' ' < /proc/$p/cmdline | grep -q '/data/opt/codex-voice/launch.bridge.json'; then exit 13; fi
done
cat /system/vendor/quasar/launch.json
'''
 launch=json.loads(ssh(station,command));count=0
 for node in launch['nodes']:
  for task in node['tasks']:
   if '--platformd' in task.get('arg',[]):
    env=task.get('envs',[])
    if any(x.startswith('LD_PRELOAD=') for x in env):raise SystemExit('Existing platform preload needs manual integration')
    task['envs']=env+['LD_PRELOAD=/data/opt/codex-voice/vqe_tap.so','ALICE_CAPTURE_SOCKET=/data/opt/codex-voice/microphone.sock'];count+=1
 if count!=1:raise SystemExit('Unexpected launch schema')
 ssh(station,'mkdir -p /data/opt/codex-voice; chmod 700 /data/opt/codex-voice')
 for name,data,mode in [('launch.bridge.json',json.dumps(launch).encode(),'600'),('vqe_tap.so',tap,'600'),('voice-agent',agent,'700'),('profile.sh',(ROOT/'station/profile.sh').read_bytes(),'700')]:upload(station,name,data,mode)
 print('Staged. Vendor configuration unchanged. Enable only after browser setup and player-hook installation.')

if __name__=='__main__':main()
