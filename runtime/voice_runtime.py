"""On-demand browser Voice bridge. PCM is transient and never logged."""
import asyncio,array,collections,contextlib,http.server,json,math,subprocess,sys,threading,time
from pathlib import Path
APP=Path(__file__).resolve().parent
from chat_voice import parse
from server import STATIONS,ssh_base

class Bridge:
 def __init__(self):
  self.browser=None;self.tab=False;self.mic=False;self.managed=False;self.policy=None;self.protocol=0;self.page=None;self.engine=None
  self.owner=None;self.session_page=None;self.starting=False;self.epoch=0;self.tasks=[];self.processes=[];self.lock=asyncio.Lock()
  self.audio_ready=asyncio.Event();self.delivery_ready=asyncio.Event();self.queue_ready=asyncio.Event();self.queue=collections.deque(maxlen=750);self.test_queue=collections.deque()
  self.reset_pending=False;self.end_reason=None;self.lifecycle={};self.last=time.monotonic();self.in_bytes=0;self.out_bytes=0;self.dropped_frames=0
  self.last_station=None;self.pending_station=None;self.pending_until=0;self.stopped_page=None
  self.levels={'microphone_peak':0.0,'microphone_rms':0.0,'speaker_peak':0.0,'speaker_rms':0.0}
  self.lease=None;self.desktop=None;self.window_tag=None;self.window_exclusive=False;self.selected_tab=None;self.window_setup_until=0
 def measure(self,pcm,source):
  samples=array.array('h',pcm)
  if not samples:return
  self.levels[source+'_peak']=max(self.levels[source+'_peak'],round(max(abs(x) for x in samples)/32768,6))
  self.levels[source+'_rms']=max(self.levels[source+'_rms'],round(math.sqrt(sum(x*x for x in samples)/len(samples))/32768,6))
 def audio_available(self):
  return bool(self.browser and self.protocol>=4 and self.tab and self.mic and self.managed and self.engine=='worklet' and self.lifecycle.get('voice_ui_open'))
 def status(self):
  armed=bool(self.browser and self.protocol>=4 and self.managed and self.policy=='delete_after' and not self.reset_pending and self.lifecycle.get('phase') in ('standby','starting','conversation'))
  return {'provider':'chatgpt_browser_voice','browser_connected':self.browser is not None,'tab_capture':self.tab,'microphone_requested':self.mic,
   'armed':armed,'ready':bool(self.owner and not self.starting and self.delivery_ready.is_set() and self.audio_available()),'starting':self.starting,
   'station':self.owner,'pcm_in_bytes':self.in_bytes,'pcm_out_bytes':self.out_bytes,'dropped_frames':self.dropped_frames,
   'managed_chat':self.managed,'conversation_policy':self.policy,'reset_pending':self.reset_pending,'audio_engine':self.engine,
   'protocol':self.protocol,'last_end_reason':self.end_reason,'pending_start':self.pending_station if time.monotonic()<self.pending_until else None,'audio_levels':dict(self.levels),'selected_tab':self.selected_tab,'window_visible':self.desktop.visible if self.desktop else None,'gateway_lease_held':bool(self.lease and self.lease.handle),'lifecycle':dict(self.lifecycle)}
 async def send(self,data):
  if self.browser:
   with contextlib.suppress(Exception):await self.browser.send(json.dumps(data))
 async def state(self):
  await self.send({'type':'state','active':bool(self.owner and self.audio_ready.is_set()),'ready':bool(self.owner and not self.starting),'session':self.epoch})
 async def _stop(self,reason='exit'):
  was_active=bool(self.owner);self.owner=None;self.session_page=None;self.starting=False;self.epoch+=1;self.audio_ready.clear();self.delivery_ready.clear();self.queue.clear();self.test_queue.clear()
  if was_active:self.end_reason=reason;self.reset_pending=True;self.stopped_page=self.page
  await self.state()
  if was_active:await self.send({'type':'finish-session'})
  tasks,self.tasks=self.tasks,[];processes,self.processes=self.processes,[]
  for task in tasks:
   if task is not asyncio.current_task():task.cancel()
  for process in processes:
   if process.returncode is None:
    with contextlib.suppress(ProcessLookupError):process.terminate()
  for process in processes:
   with contextlib.suppress(Exception):await asyncio.wait_for(process.wait(),2)
 async def stop(self,reason='exit',epoch=None):
  async with self.lock:
   if epoch is None or epoch==self.epoch:await self._stop(reason)
 async def request(self,station,text):
  async with self.lock:
   if station not in STATIONS:return {'accepted':False,'reason':'station'}
   intent=parse(text)
   if not intent:return {'accepted':False,'reason':'alice'}
   if intent.action=='exit':
    if self.pending_station==station:self.pending_station=None
    if self.owner==station:await self._stop()
    return {'accepted':True,'action':'exit'}
   if self.owner:
    return {'accepted':self.owner==station,'action':'active' if self.owner==station else 'busy','reason':'busy' if self.owner!=station else 'already_started'}
   if not self.status()['armed']:
    if self.browser and self.reset_pending and self.last_station==station and not self.lifecycle.get('user_navigation') and self.lifecycle.get('phase') in ('standby','starting','conversation','ending','cleanup','new') and not self.lifecycle.get('cleanup_stage','').startswith('failed_'):
     self.pending_station=station;self.pending_until=time.monotonic()+75
     return {'accepted':True,'action':'waiting_cleanup'}
    return {'accepted':False,'reason':'bridge_not_armed'}
   if self.lease and not self.lease.acquire():return {'accepted':False,'reason':'gateway_busy'}
   self.owner=station;self.session_page=self.page;self.starting=True;self.epoch+=1;epoch=self.epoch;self.last=time.monotonic()
   self.last_station=station;self.pending_station=None
   self.window_setup_until=0
   for key in self.levels:self.levels[key]=0.0
   self.audio_ready.clear();self.delivery_ready.clear();self.queue.clear();self.queue_ready.clear()
   await self.send({'type':'start-session','session':epoch})
   self.tasks=[asyncio.create_task(self.start_audio(station,epoch))]
   return {'accepted':True,'action':'preparing','initial_question_replay':False}
 async def spawn(self,args,epoch,**kwargs):
  creation=asyncio.create_task(asyncio.create_subprocess_exec(*args,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),**kwargs))
  try:process=await asyncio.shield(creation)
  except asyncio.CancelledError:
   process=await creation
   if process.returncode is None:process.terminate()
   with contextlib.suppress(Exception):await asyncio.wait_for(process.wait(),2)
   raise
  async with self.lock:
   if epoch!=self.epoch or not self.owner:
    if process.returncode is None:process.terminate()
    with contextlib.suppress(Exception):await asyncio.wait_for(process.wait(),2)
    raise asyncio.CancelledError()
   self.processes.append(process)
  return process
 async def start_audio(self,station,epoch):
  try:
   args=ssh_base(STATIONS[station])
   capture=await self.spawn([*args,'exec /data/opt/codex-voice/voice-agent mic'],epoch,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
   playback=await self.spawn([*args,'exec aplay -q -D default -t raw -f S16_LE -c 1 -r 16000'],epoch,stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
   self.tasks.append(asyncio.create_task(self.capture(capture,epoch)))
   await asyncio.wait_for(self.audio_ready.wait(),25)
   if epoch!=self.epoch:return
   await self.state()
   # Prime the 60 ms jitter buffer. A worklet acknowledgement proves delivery
   # before the first captured words are drained from the bounded RAM queue.
   for _ in range(4):await self.browser.send(bytes(640));await asyncio.sleep(.02)
   await asyncio.wait_for(self.delivery_ready.wait(),4)
   await asyncio.wait_for(self.queue_ready.wait(),4)
   if playback.returncode is not None or not self.audio_available():raise RuntimeError('browser_or_playback_ended')
   self.starting=False;self.last=time.monotonic();await self.state()
   self.tasks.extend([asyncio.create_task(self.forward(epoch)),asyncio.create_task(self.watch(epoch))])
  except asyncio.CancelledError:pass
  except Exception:asyncio.create_task(self.stop('startup_audio_not_confirmed',epoch))
 async def capture(self,process,epoch):
  try:
   while self.owner and epoch==self.epoch:
    pcm=await asyncio.wait_for(process.stdout.readexactly(640),5);self.in_bytes+=len(pcm);self.measure(pcm,'microphone')
    if len(self.queue)==self.queue.maxlen:self.dropped_frames+=1
    self.queue.append(pcm);self.queue_ready.set()
  except (Exception,asyncio.CancelledError):pass
  finally:
   if self.owner and epoch==self.epoch:asyncio.create_task(self.stop('capture_ended',epoch))
 async def test_audio(self,pcm):
  async with self.lock:
   if not self.status()['ready'] or not self.audio_available() or self.test_queue:return False
   if not isinstance(pcm,bytes) or not 640<=len(pcm)<=320000 or len(pcm)%640:return False
   self.test_queue.extend(pcm[i:i+640] for i in range(0,len(pcm),640));self.queue_ready.set();return True
 async def reload_extension(self):
  async with self.lock:
   if not self.browser or self.owner or self.reset_pending or self.lifecycle.get('owned_conversation') or not self.lifecycle.get('root') or self.lifecycle.get('phase') not in ('idle','standby'):return False
   await self.send({'type':'reload-extension'});return True
 async def forward(self,epoch):
  try:
   deadline=time.monotonic()
   while self.owner and epoch==self.epoch:
    if not self.queue and not self.test_queue:
     self.queue_ready.clear();await self.queue_ready.wait()
    if not self.owner or epoch!=self.epoch:return
    if self.test_queue:
     await self.browser.send(self.test_queue.popleft())
     if not self.test_queue:self.queue.clear()
    elif self.queue:await self.browser.send(self.queue.popleft())
    deadline=max(deadline+.02,time.monotonic());await asyncio.sleep(max(0,deadline-time.monotonic()))
  except (Exception,asyncio.CancelledError):
   if self.owner and epoch==self.epoch:asyncio.create_task(self.stop('audio_transport_ended',epoch))
 async def watch(self,epoch):
  while self.owner and epoch==self.epoch:
   await asyncio.sleep(2)
   if time.monotonic()-self.last>600 or any(p.returncode is not None for p in self.processes):
    asyncio.create_task(self.stop('timeout_or_audio_ended',epoch));return
 async def hello(self,data):
  async with self.lock:
   self.protocol=data.get('protocol',0) if type(data.get('protocol')) is int else 0
   self.tab=bool(data.get('tab_capture'));self.mic=bool(data.get('microphone_requested'));self.managed=bool(data.get('managed_chat'))
   self.policy='delete_after' if data.get('conversation_policy')=='delete_after' else None
   self.lifecycle={k:bool(data.get(k)) for k in ('fresh_document','owned_conversation','user_navigation','root','voice_ui_open','cleanup_submitted')}
   if data.get('lifecycle') in ('idle','new','standby','starting','conversation','ending','cleanup'):self.lifecycle['phase']=data['lifecycle']
   if data.get('cleanup_stage') in ('idle','history','menu','remove','dialog','submit','verify','done','failed_identity','failed_history','failed_menu','failed_remove','failed_dialog','failed_submit','failed_verify'):self.lifecycle['cleanup_stage']=data['cleanup_stage']
   version=data.get('version');self.lifecycle['version']=version if isinstance(version,str) and len(version)<16 else None
   page=data.get('page_id');self.page=page if isinstance(page,str) and 0<len(page)<100 else None
   self.engine='worklet' if data.get('audio_engine')=='worklet' else None
   tag=data.get('window_tag');self.window_tag=tag if isinstance(tag,str) and len(tag)==27 else None
   self.selected_tab=data.get('selected_tab') if type(data.get('selected_tab')) is int else None
   self.window_exclusive=bool(data.get('window_exclusive'))
   if self.lifecycle.get('phase')=='standby' and not self.lifecycle.get('owned_conversation') and self.managed and (not self.reset_pending or self.page!=self.stopped_page):
    self.reset_pending=False
    if self.desktop and self.window_exclusive:self.desktop.apply(self.window_tag,time.monotonic()<self.window_setup_until)
    if self.lease:self.lease.release()
    pending=self.pending_station;self.pending_station=None
    if pending and time.monotonic()<self.pending_until:asyncio.create_task(self.request(pending,'GPT'))
   elif self.lifecycle.get('user_navigation') or self.lifecycle.get('cleanup_stage','').startswith('failed_'):
    self.pending_station=None
   if self.owner:
    if self.page!=self.session_page or self.lifecycle.get('user_navigation') or self.lifecycle.get('phase')=='cleanup':await self._stop('browser_page_ended')
    elif self.audio_available():self.audio_ready.set()
    elif not self.starting:await self._stop('browser_audio_ended')
    else:self.audio_ready.clear()
   await self.state()
 def sync_window(self):
  if self.desktop and self.window_exclusive and not self.lifecycle.get('user_navigation'):
   phase=self.lifecycle.get('phase')
   if self.owner or phase in ('standby','ending','cleanup'):
    self.desktop.apply(self.window_tag,time.monotonic()<self.window_setup_until)
 async def window_watch(self):
  while True:
   self.sync_window()
   await asyncio.sleep(.3)
 async def websocket(self,ws):
  if ws.request.path!='/browser' or self.browser:await ws.close();return
  self.browser=ws;self.tab=False;self.mic=False;self.managed=False
  try:
   async for message in ws:
    if isinstance(message,bytes):
     if self.owner and not self.starting and self.audio_available() and 0<len(message)<=6400 and len(message)%2==0 and len(self.processes)==2:
      process=self.processes[1]
      if process.stdin and not process.stdin.is_closing():process.stdin.write(message);await process.stdin.drain();self.out_bytes+=len(message);self.measure(message,'speaker')
     continue
    data=json.loads(message)
    if not isinstance(data,dict):continue
    if data.get('type')=='hello':await self.hello(data)
    elif data.get('type')=='audio-ack' and data.get('session')==self.epoch and self.owner and self.audio_ready.is_set():self.delivery_ready.set()
    elif data.get('type')=='heartbeat':await self.state()
  except Exception:pass
  finally:
   self.pending_station=None
   await self.stop('browser_disconnected');self.browser=None;self.tab=False;self.mic=False;self.managed=False

bridge=Bridge();loop=None
class Control(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  if self.path!='/status' or self.headers.get('Origin'):self.send_error(403);return
  body=json.dumps(bridge.status()).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def do_POST(self):
  if self.path not in ('/request','/test-audio','/reload-extension','/window-setup') or self.headers.get('Origin') or self.headers.get('X-Voice-Control')!='local':self.send_error(403);return
  future=None
  try:
   size=int(self.headers.get('Content-Length',0))
   if self.path=='/test-audio':
    assert self.headers.get('Content-Type')=='application/octet-stream' and 640<=size<=320000 and size%640==0
    pcm=self.rfile.read(size)
    future=asyncio.run_coroutine_threadsafe(bridge.test_audio(pcm),loop);result={'accepted':future.result(timeout=7)}
   elif self.path=='/reload-extension':
    assert size==2 and self.rfile.read(size)==b'{}'
    future=asyncio.run_coroutine_threadsafe(bridge.reload_extension(),loop);result={'accepted':future.result(timeout=7)}
   elif self.path=='/window-setup':
    assert 0<size<=64
    data=json.loads(self.rfile.read(size));assert type(data.get('enabled')) is bool
    assert bridge.owner is None
    bridge.window_setup_until=time.monotonic()+180 if data['enabled'] else 0
    result={'accepted':True}
   else:
    assert 0<size<=8192
    data=json.loads(self.rfile.read(size));assert isinstance(data.get('text'),str) and len(data['text'])<=2000
    future=asyncio.run_coroutine_threadsafe(bridge.request(data['station'],data['text']),loop);result=future.result(timeout=7)
   body=json.dumps(result).encode();self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
  except Exception:
   if future:future.cancel()
   self.send_error(503,'Voice bridge unavailable')
async def main():
 global loop
 from websockets.asyncio.server import serve
 from voice_desktop import VoiceWindow,GatewayLease
 bridge.desktop=VoiceWindow();bridge.lease=GatewayLease()
 loop=asyncio.get_running_loop();extension=json.loads((APP/'voice-runtime.json').read_text())['extension_id']
 http_server=http.server.ThreadingHTTPServer(('127.0.0.1',8771),Control);threading.Thread(target=http_server.serve_forever,daemon=True).start()
 async with serve(bridge.websocket,'127.0.0.1',8770,origins=['chrome-extension://'+extension],max_size=16384,ping_interval=20,max_queue=8):
  watch=asyncio.create_task(bridge.window_watch())
  try:await asyncio.Future()
  finally:
   watch.cancel();await bridge.stop('shutdown');bridge.lease.release();http_server.shutdown()
if __name__=='__main__':
 try:asyncio.run(main())
 except KeyboardInterrupt:pass
