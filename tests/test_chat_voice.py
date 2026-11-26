import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
from chat_voice import parse,Coordinator
CONFIG={'provider':'chatgpt_browser_voice','enabled':True,'short_chat_alias':False,'idle_timeout_seconds':120}
class Ready:
 def ready(self):return True
class Tests(unittest.TestCase):
 def test_explicit_prefixes(self):
  for phrase in ('Алиса, GPT объясни радугу','Алиса чатгпт объясни радугу','ChatGPT: объясни радугу','алиса чат гпт объясни радугу'):
   self.assertEqual(parse(phrase).action,'turn')
  self.assertEqual(parse('Алиса, GPT').action,'enter')
 def test_native_alice_and_music_untouched(self):
  for phrase in ('Алиса, который час','включи Get Lucky с ютуба','Алиса включи музыку','объясни ChatGPT','включи подкаст про гпт','чат расскажи шутку','GPTшный ответ'):
   self.assertIsNone(parse(phrase),phrase)
 def test_short_chat_is_opt_in(self):
  self.assertIsNotNone(parse('Алиса, чат расскажи шутку',True))
 def test_unready_bridge_never_owns_station(self):
  c=Coordinator(CONFIG);self.assertEqual(c.reserve('1','GPT вопрос'),'unavailable');self.assertIsNone(c.owner)
 def test_one_speaker_and_normal_alice_during_session(self):
  c=Coordinator(CONFIG,Ready());self.assertEqual(c.reserve('1','GPT'),'reserved');self.assertEqual(c.reserve('2','GPT'),'busy');self.assertEqual(c.reserve('1','Алиса выключи свет'),'alice')
  self.assertEqual(c.reserve('1','GPT стоп'),'exit');self.assertEqual(c.reserve('2','GPT'),'reserved')
 def test_timeout_and_disconnect(self):
  now=[0];c=Coordinator(CONFIG,Ready(),clock=lambda:now[0]);c.reserve('1','GPT');now[0]=121;self.assertEqual(c.reserve('2','GPT'),'reserved');c.disconnect('2');self.assertIsNone(c.owner)
 def test_preview_has_no_side_effects_or_transcript(self):
  c=Coordinator(CONFIG,Ready());r=c.preview('1','GPT личный вопрос');self.assertIsNone(c.owner);self.assertFalse(r['will_cancel_alice']);self.assertNotIn('query',r);self.assertNotIn('text',r)
 def test_disabled_mode(self):
  c=Coordinator({**CONFIG,'enabled':False},Ready());self.assertEqual(c.reserve('1','GPT'),'unavailable')
if __name__=='__main__':unittest.main()
