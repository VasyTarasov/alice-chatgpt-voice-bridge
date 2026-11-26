"""Own-window visibility and the existing Gateway's kernel resource lock.

No profile/session files are read. The browser endpoint is local metadata only.
"""
import ctypes,json,os,re
from pathlib import Path

APP=Path(__file__).resolve().parent
SETTINGS=APP/'local_paths.json'
_paths=json.loads(SETTINGS.read_text(encoding='utf-8')) if SETTINGS.exists() else {}
def local_path(key,default):
 value=Path(_paths.get(key,default)).expanduser()
 return value if value.is_absolute() else (APP.parent/value).resolve()
PROFILE=local_path('browser_profile','.local/browser-profile')
LOCK=local_path('browser_lock','.local/browser.lock')
LOCK.parent.mkdir(parents=True,exist_ok=True)
BROKER=APP/'browser-broker.json'

class GatewayLease:
 def __init__(self,path=LOCK):self.path=Path(path);self.handle=None
 def acquire(self):
  if self.handle:return True
  handle=None
  try:
   handle=self.path.open('r+b') if self.path.exists() else self.path.open('w+b')
   handle.seek(0,2)
   if handle.tell()==0:handle.write(b'0');handle.flush()
   handle.seek(0)
   if os.name=='nt':
    import msvcrt
    msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
   else:
    import fcntl
    fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
   self.handle=handle;return True
  except OSError:
   if handle:handle.close()
   return False
 def release(self):
  if not self.handle:return
  handle,self.handle=self.handle,None
  try:
   handle.seek(0)
   if os.name=='nt':
    import msvcrt
    msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
   else:
    import fcntl
    fcntl.flock(handle.fileno(),fcntl.LOCK_UN)
  finally:handle.close()

class VoiceWindow:
 def __init__(self):self.visible=None
 def apply(self,tag,show):
  if os.name!='nt' or not re.fullmatch(r'AliceVoice-[a-f0-9]{16}',tag or ''):return False
  from ctypes import wintypes
  user=ctypes.windll.user32
  user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
  user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
  user.ShowWindowAsync.argtypes=[wintypes.HWND,ctypes.c_int]
  user.IsWindowVisible.argtypes=[wintypes.HWND];user.IsIconic.argtypes=[wintypes.HWND]
  found=[]
  callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
  def visit(hwnd,_):
   title=ctypes.create_unicode_buffer(1024);kind=ctypes.create_unicode_buffer(128)
   user.GetWindowTextW(hwnd,title,1024);user.GetClassNameW(hwnd,kind,128)
   if kind.value=='Chrome_WidgetWin_1' and title.value.startswith(tag+' · '):found.append(hwnd)
   return True
  user.EnumWindows(callback(visit),0)
  if len(found)!=1:self.visible=None;return False
  hwnd=found[0]
  if show:
   if not user.IsWindowVisible(hwnd) or user.IsIconic(hwnd):user.ShowWindowAsync(hwnd,9)
  elif user.IsWindowVisible(hwnd):user.ShowWindowAsync(hwnd,0)
  self.visible=bool(user.IsWindowVisible(hwnd));return True

def broker_endpoint(profile=PROFILE):
 try:
  d=json.loads(BROKER.read_text(encoding='utf-8'))
  if Path(d['profile']).resolve()!=Path(profile).resolve():return None
  endpoint=d['endpoint']
  if not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}',endpoint):return None
  return endpoint
 except (OSError,ValueError,KeyError,TypeError):return None
