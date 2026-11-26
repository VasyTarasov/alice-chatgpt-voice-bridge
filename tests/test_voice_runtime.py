import asyncio,json,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
from voice_runtime import Bridge

def hello(page='fresh',**kw):
 d=dict(protocol=4,version='0.4.0',tab_capture=False,microphone_requested=False,managed_chat=True,conversation_policy='delete_after',page_id=page,audio_engine=None,lifecycle='standby',voice_ui_open=False,owned_conversation=False)
 d.update(kw);return d
class Browser:
 def __init__(self):self.messages=[];self.binary=[];self.ack=None
 async def send(self,data):
  if isinstance(data,bytes):
   self.binary.append(data)
   if self.ack and len(self.binary)==4:self.ack.set()
  else:self.messages.append(json.loads(data))
class Stream:
 def __init__(self):self.q=asyncio.Queue()
 async def readexactly(self,n):return await self.q.get()
class Process:
 def __init__(self):self.returncode=None;self.terminated=False;self.stdout=Stream()
 def terminate(self):self.terminated=True;self.returncode=0
 async def wait(self):return 0
async def parked(*args):await asyncio.Future()
async def until(condition,timeout=1):
 async with asyncio.timeout(timeout):
  while not condition():await asyncio.sleep(.005)
class Tests(unittest.IsolatedAsyncioTestCase):
 async def standby(self):
  b=Bridge();b.browser=Browser();await b.hello(hello());return b
 async def reserve(self,b):
  with patch.object(b,'start_audio',side_effect=parked):await b.request('1','GPT');await asyncio.sleep(0)
 async def test_standby_is_armed_with_voice_closed_and_no_processes(self):
  b=await self.standby();self.assertTrue(b.status()['armed']);self.assertFalse(b.status()['ready']);self.assertFalse(b.mic);self.assertFalse(b.processes)
  self.assertFalse(any(m['type']=='start-session' for m in b.browser.messages))
 async def test_command_reserves_and_starts_from_closed_voice(self):
  b=await self.standby()
  with patch.object(b,'start_audio',side_effect=parked):
   r=await b.request('1','Алиса GPT');self.assertTrue(r['accepted']);self.assertEqual(r['action'],'preparing');await asyncio.sleep(0)
  self.assertEqual(b.owner,'1');self.assertTrue(b.starting);self.assertTrue(any(m['type']=='start-session' for m in b.browser.messages));await b.stop()
 async def test_unmanaged_page_and_old_extension_do_not_start(self):
  for change in ({'managed_chat':False},{'protocol':3},{'conversation_policy':None},{'lifecycle':'cleanup'}):
   b=await self.standby();await b.hello(hello(**change))
   with patch.object(b,'start_audio') as start:
    self.assertFalse((await b.request('1','GPT'))['accepted']);start.assert_not_called()
 async def test_native_alice_does_not_start(self):
  b=await self.standby()
  self.assertFalse((await b.request('1','Алиса который час'))['accepted']);self.assertIsNone(b.owner)
 async def test_exclusive_owner_and_wrong_exit(self):
  b=await self.standby();await self.reserve(b)
  self.assertFalse((await b.request('2','GPT'))['accepted']);await b.request('2','GPT стоп');self.assertEqual(b.owner,'1');await b.stop()
 async def test_exit_terminates_and_does_not_reopen_voice(self):
  b=await self.standby();await self.reserve(b);p=[Process(),Process()];b.processes=p
  await b.request('1','GPT стоп');self.assertIsNone(b.owner);self.assertTrue(all(x.terminated for x in p));self.assertTrue(b.reset_pending)
  self.assertEqual(sum(m['type']=='finish-session' for m in b.browser.messages),1)
  before=sum(m['type']=='start-session' for m in b.browser.messages)
  await b.hello(hello('next'));self.assertTrue(b.status()['armed']);self.assertFalse(b.status()['ready']);self.assertFalse(b.reset_pending)
  self.assertEqual(sum(m['type']=='start-session' for m in b.browser.messages),before)
 async def test_closing_mic_in_active_conversation_finishes(self):
  b=await self.standby();await self.reserve(b);b.starting=False
  await b.hello(hello(lifecycle='conversation',owned_conversation=True));self.assertIsNone(b.owner);self.assertTrue(b.reset_pending)
 async def test_stale_task_cannot_end_newer_session(self):
  b=await self.standby();await self.reserve(b);epoch=b.epoch
  await b.stop('old',epoch-1);self.assertEqual(b.owner,'1');await b.stop()
 async def test_early_words_wait_for_worklet_ack_and_keep_order(self):
  b=await self.standby();capture=Process();playback=Process();frames=[bytes([n])*640 for n in (1,2,3)]
  for f in frames:capture.stdout.q.put_nowait(f)
  created=[capture,playback]
  async def spawn(*args,**kwargs):return created.pop(0)
  with patch('voice_runtime.asyncio.create_subprocess_exec',side_effect=spawn):
   await b.request('1','GPT');await until(lambda:len(b.queue)==3)
   self.assertEqual(b.browser.binary,[],'no microphone frames before browser is ready')
   b.browser.ack=b.delivery_ready
   await b.hello(hello(tab_capture=True,microphone_requested=True,audio_engine='worklet',voice_ui_open=True,lifecycle='conversation',owned_conversation=True))
   await until(lambda:len(b.browser.binary)>=7)
   self.assertEqual(b.browser.binary[:4],[bytes(640)]*4)
   self.assertEqual(b.browser.binary[4:7],frames);self.assertTrue(b.status()['ready']);await b.stop()
  self.assertTrue(capture.terminated and playback.terminated)
 async def test_cancel_during_process_creation_closes_late_child(self):
  b=await self.standby();p=Process();entered=asyncio.Event();release=asyncio.Event()
  async def spawn(*args,**kwargs):entered.set();await release.wait();return p
  with patch('voice_runtime.asyncio.create_subprocess_exec',side_effect=spawn):
   await b.request('1','GPT');await entered.wait();await b.stop();release.set();await until(lambda:p.terminated)
 async def test_cleanup_diagnostics_are_content_free(self):
  b=await self.standby();await b.hello(hello(lifecycle='cleanup',cleanup_stage='failed_menu'))
  self.assertEqual(b.status()['lifecycle']['cleanup_stage'],'failed_menu')
  self.assertFalse({'page_id','text','transcript','samples','token'}&b.status().keys())
 async def test_synthetic_audio_only_enters_a_ready_owned_conversation(self):
  b=await self.standby();pcm=bytes([3])*1280
  self.assertFalse(await b.test_audio(pcm));await self.reserve(b)
  self.assertFalse(await b.test_audio(pcm))
  await b.hello(hello(tab_capture=True,microphone_requested=True,audio_engine='worklet',voice_ui_open=True,lifecycle='conversation',owned_conversation=True))
  b.starting=False;b.delivery_ready.set()
  self.assertFalse(await b.test_audio(bytes(641)))
  self.assertTrue(await b.test_audio(pcm));self.assertFalse(await b.test_audio(pcm),'do not overlap diagnostic phrases')
  b.queue.append(bytes([8])*640)
  forward=asyncio.create_task(b.forward(b.epoch))
  await until(lambda:len(b.browser.binary)==2)
  self.assertEqual(b.browser.binary,[pcm[:640],pcm[640:]],'diagnostic order is preserved')
  self.assertEqual(len(b.queue),0,'stale room audio does not replay after diagnostic')
  forward.cancel();await b.stop();self.assertFalse(b.test_queue)
 async def test_extension_reload_is_limited_to_idle_empty_tab(self):
  b=await self.standby();self.assertFalse(await b.reload_extension())
  await b.hello(hello(root=True));self.assertTrue(await b.reload_extension())
  self.assertEqual(b.browser.messages[-1]['type'],'reload-extension')
  await self.reserve(b);self.assertFalse(await b.reload_extension());await b.stop()
  self.assertFalse(await b.reload_extension(),'pending cleanup must survive updates')
 async def test_gateway_busy_prevents_voice_and_window_is_scoped(self):
  from types import SimpleNamespace
  from unittest.mock import Mock
  b=await self.standby();b.lease=SimpleNamespace(handle=None,acquire=Mock(return_value=False),release=Mock())
  self.assertEqual((await b.request('1','GPT'))['reason'],'gateway_busy');self.assertIsNone(b.owner)
  b.desktop=SimpleNamespace(visible=None,apply=Mock());b.window_tag='AliceVoice-'+'a'*16;b.window_exclusive=True
  b.sync_window();b.desktop.apply.assert_called_with(b.window_tag,False)
  b.owner='1';b.sync_window();b.desktop.apply.assert_called_with(b.window_tag,False)
  calls=b.desktop.apply.call_count;b.window_exclusive=False;b.sync_window();self.assertEqual(b.desktop.apply.call_count,calls)
  b.window_exclusive=True;b.lifecycle['user_navigation']=True;b.sync_window();self.assertEqual(b.desktop.apply.call_count,calls)
 async def test_reentry_waits_for_cleanup_and_starts_once_ready(self):
  b=await self.standby();await self.reserve(b);await b.stop()
  r=await b.request('1','GPT');self.assertEqual(r['action'],'waiting_cleanup');self.assertIsNone(b.owner)
  self.assertFalse((await b.request('2','GPT'))['accepted'])
  await b.hello(hello());await asyncio.sleep(0);self.assertIsNone(b.owner,'a stale standby heartbeat cannot skip cleanup')
  with patch.object(b,'start_audio',side_effect=parked):
   await b.hello(hello('next'));await until(lambda:b.owner=='1')
  self.assertIsNone(b.pending_station);await b.stop()
 async def test_queued_reentry_can_be_cancelled_and_cannot_pass_failed_cleanup(self):
  b=await self.standby();await self.reserve(b);await b.stop();await b.request('1','GPT')
  await b.request('1','GPT стоп');await b.hello(hello('next'));await asyncio.sleep(0);self.assertIsNone(b.owner)
  b.reset_pending=True
  await b.hello(hello(lifecycle='cleanup',cleanup_stage='failed_identity'))
  self.assertFalse((await b.request('1','GPT'))['accepted']);self.assertIsNone(b.pending_station)
 async def test_expired_reentry_does_not_start_later(self):
  b=await self.standby();await self.reserve(b);await b.stop();await b.request('1','GPT');b.pending_until=0
  await b.hello(hello('next'));await asyncio.sleep(0);self.assertIsNone(b.owner);self.assertIsNone(b.pending_station)
if __name__=='__main__':unittest.main()
