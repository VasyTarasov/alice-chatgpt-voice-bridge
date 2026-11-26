"""Content-free publication audit of an explicit source-only file allowlist."""
import ipaddress,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOP={'README.md','README.en.md','LICENSE','THIRD_PARTY.md','CITATION.cff','CHANGELOG.md','requirements.txt','.gitignore','.gitattributes'}
FILES={
 'runtime':{'server.py','chat_voice.py','media_relay.py','voice_runtime.py','voice_desktop.py','voice_station_control.py','launch_voice_browser.py','index.html','app.js','style.css'},
 'extension':{'manifest.json','background.js','transport.js','session-policy.js','ui-actions.js','microphone.js','pcm-worklet.js'},
 'configs':{'config.example.json','voice-runtime.example.json','local_paths.example.json','chat_voice.json'},
 'station':{'voice_agent.go','profile.sh'},
 'scripts':{'init_config.py','build_station.py','stage_station.py','start.ps1','stop.ps1','audit_release.py'},
 'tests':{'test_chat_voice.py','test_voice_runtime.py','test_voice_station_control.py','test_voice_extension.cjs','test_voice_owned_chats.cjs','test_voice_end_ui.cjs','test_voice_menu_events.cjs'},
 'integrations/ytm-alice':{'apply.py','chatgpt_voice.go','gpt_voice_test.go','chatgpt_hook_patch.py','voice_gate_patch.py','media_relay.go','media-relay.patch','pc_media_relay.py'},
 'licenses':{'ytm-alice-MIT.txt'},
 '.github/workflows':{'test.yml'},'.github/ISSUE_TEMPLATE':{'bug_report.yml'},
 'docs':{'SETUP.md','ARCHITECTURE.md','BROWSER.md','GATEWAY.md','PRIVACY.md','VALIDATION.md','TROUBLESHOOTING.md'},
}
def source_files():
 names=set(TOP)
 for directory,items in FILES.items():names.update(directory+'/'+name for name in items)
 return [ROOT/name for name in sorted(names)]

def audit():
 failures=[];files=source_files()
 patterns=[('private-key',re.compile(r'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----')),
  ('personal-path',re.compile(r'[A-Za-z]:[\\/]Users[\\/]|/(?:home|Users)/[^/\s]+/')),
  ('credential',re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,})\b')),
  ('email',re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'))]
 for p in files:
  name=p.relative_to(ROOT).as_posix()
  if not p.is_file():failures.append((name,'missing'));continue
  if p.is_symlink():failures.append((name,'symlink'));continue
  text=p.read_text(encoding='utf-8-sig')
  if any(ord(c)<32 and c not in '\r\n\t' for c in text):failures.append((name,'control-character'))
  for label,pattern in patterns:
   if pattern.search(text):failures.append((name,label))
  for value in re.findall(r'(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])',text):
   try:address=ipaddress.ip_address(value)
   except ValueError:continue
   if not (address.is_loopback or address in ipaddress.ip_network('192.0.2.0/24')):failures.append((name,'non-example-address'))
  if p.suffix=='.json':json.loads(text)
 manifest=json.loads((ROOT/'extension/manifest.json').read_text())
 if 'key' in manifest:failures.append(('extension/manifest.json','fixed-identity'))
 # Check the tracked set as well when inside the release repository.
 if (ROOT/'.git').exists():
  import subprocess
  tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
  expected={p.relative_to(ROOT).as_posix() for p in files}
  failures.extend((name,'unexpected-tracked-file') for name in tracked if name and name not in expected)
 if failures:
  print(json.dumps({'ok':False,'findings':failures},ensure_ascii=False));return 1
 print(json.dumps({'ok':True,'source_files':len(files),'personal_data_findings':0,'binary_payloads':0}));return 0

if __name__=='__main__':sys.exit(audit())
