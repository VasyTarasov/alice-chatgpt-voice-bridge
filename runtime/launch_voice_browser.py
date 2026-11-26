"""Launch a caller-selected existing Chrome profile; never read its contents."""
import json,os,shutil,socket,subprocess,time,urllib.request
from pathlib import Path
from voice_desktop import PROFILE,BROKER,GatewayLease,broker_endpoint

def healthy(endpoint):
 try:
  with urllib.request.urlopen(endpoint+'/json/version',timeout=2) as r:return r.status==200
 except OSError:return False

def main():
 endpoint=broker_endpoint()
 if endpoint and healthy(endpoint):print('shared_browser_ready=true');return
 if not PROFILE.is_dir():raise SystemExit('Choose an existing dedicated Chrome profile in local_paths.json; log in manually first.')
 lease=GatewayLease()
 if not lease.acquire():raise SystemExit('Browser resource is busy. Retry after the other integration finishes.')
 try:
  candidates=[shutil.which('chrome')]
  for variable in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA'):
   if os.environ.get(variable):candidates.append(str(Path(os.environ[variable])/'Google/Chrome/Application/chrome.exe'))
  chrome=next((p for p in candidates if p and Path(p).is_file()),None)
  if not chrome:raise SystemExit('Google Chrome executable not found')
  with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
  endpoint=f'http://127.0.0.1:{port}'
  args=[chrome,'--user-data-dir='+str(PROFILE),'--remote-debugging-address=127.0.0.1',f'--remote-debugging-port={port}','--no-first-run','--no-default-browser-check','--start-minimized','https://chatgpt.com/']
  process=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  for _ in range(120):
   if healthy(endpoint):break
   if process.poll() is not None:raise SystemExit('Close this profile before its first shared-browser launch; no process was terminated.')
   time.sleep(.25)
  else:raise SystemExit('Local browser endpoint not ready. Check whether this profile is already open.')
  temporary=BROKER.with_suffix('.new')
  temporary.write_text(json.dumps({'profile':str(PROFILE),'pid':process.pid,'endpoint':endpoint}),encoding='utf-8');temporary.replace(BROKER)
  print('shared_browser_started=true')
 finally:lease.release()

if __name__=='__main__':main()
