"""Known-path station control; never opens SSH key files or logs audio."""
import argparse,http.client,json,time
from pathlib import Path
from server import STATIONS,ssh
SETTINGS=Path(__file__).resolve().parent/'voice-runtime.json'

def targets(selected=None):
 data=json.loads(SETTINGS.read_text());ids=data.get('stations',[data.get('station','1')])
 if selected and selected!='all':ids=[selected]
 elif selected=='all':ids=list(dict.fromkeys(ids+data.get('wake_stations',[])))
 if not ids or any(x not in STATIONS for x in ids):raise ValueError('Unknown voice station')
 return list(dict.fromkeys(ids))

def mark(enabled,station):
 data=json.loads(SETTINGS.read_text());ids=data.get('wake_stations',[])
 data['wake_stations']=sorted(set(ids+[station]) if enabled else set(ids)-{station})
 temporary=SETTINGS.with_suffix('.new');temporary.write_text(json.dumps(data,indent=2));temporary.replace(SETTINGS)
def stop_station(station):
 mark(False,station)
 try:
  c=http.client.HTTPConnection('127.0.0.1',8771,timeout=5)
  c.request('POST','/request',json.dumps({'station':station,'text':'GPT стоп'}),{'Content-Type':'application/json','X-Voice-Control':'local'})
  c.getresponse().read(8192);c.close()
 except Exception:pass
 ssh(STATIONS[station],'''rm -f /data/opt/codex-voice/enabled
active=0
for p in $(pidof quasar_launcher2); do
 if tr '\\000' ' ' < /proc/$p/cmdline | grep -q '/data/opt/codex-voice/launch.bridge.json'; then active=1; fi
done
if [ "$active" = 1 ]; then /data/opt/codex-voice/profile.sh stock >/dev/null 2>&1; fi
''',30)
 print('voice_stopped_stock_alice_station='+station)
def enable_station(station,only_if_ready=False):
 c=http.client.HTTPConnection('127.0.0.1',8771,timeout=4);c.request('GET','/status');data=json.loads(c.getresponse().read(8192));c.close()
 if not (data.get('armed') or data.get('ready')):
  if only_if_ready:return
  raise RuntimeError('BrowserVoiceNotReady')
 active=ssh(STATIONS[station],'''for p in $(pidof quasar_launcher2); do
 if tr '\\000' ' ' < /proc/$p/cmdline | grep -q '/data/opt/codex-voice/launch.bridge.json'; then echo active; break; fi
done''',10).strip()=='active'
 if active:
  ssh(STATIONS[station],f"printf {station} > /data/opt/codex-voice/station-id; touch /data/opt/codex-voice/enabled",10)
  mark(True,station);print('voice_wake_enabled_station='+station);return
 ssh(STATIONS[station],'/data/opt/codex-voice/profile.sh bridge >/dev/null 2>&1',30)
 try:
  time.sleep(8)
  data=json.loads(ssh(STATIONS[station],'/data/opt/codex-voice/voice-agent probe',10))
  assert data['samples']>=16000
  ssh(STATIONS[station],f"/data/opt/codex-voice/profile.sh commit; printf {station} > /data/opt/codex-voice/station-id; touch /data/opt/codex-voice/enabled",15)
  print('voice_wake_enabled_station='+station)
  mark(True,station)
 except Exception:
  stop_station(station);raise
def main():
 parser=argparse.ArgumentParser();parser.add_argument('action',choices=['enable','ensure','stop']);parser.add_argument('station',nargs='?',choices=['1','2','all'])
 args=parser.parse_args();failed=[]
 for station in targets(args.station or ('all' if args.action=='stop' else None)):
  try:
   if args.action=='stop':stop_station(station)
   else:enable_station(station,only_if_ready=args.action=='ensure')
  except Exception:failed.append(station)
 if failed:raise SystemExit('voice_station_operation_failed='+','.join(failed))

if __name__=='__main__':main()
