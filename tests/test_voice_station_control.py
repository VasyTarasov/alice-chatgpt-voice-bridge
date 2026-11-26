import json,sys,uuid,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
import voice_station_control as control

class Tests(unittest.TestCase):
 def setUp(self):
  self.path=Path(__file__).resolve().parent/('voice-station-settings-test-'+uuid.uuid4().hex+'.json')
  self.path.write_text(json.dumps({'station':'1','stations':['1','2'],'wake_stations':['1']}))
  self.setting=patch.object(control,'SETTINGS',self.path);self.setting.start()
 def tearDown(self):self.setting.stop();self.path.unlink(missing_ok=True)
 def test_default_controls_both_and_explicit_selection_is_scoped(self):
  self.assertEqual(control.targets(),['1','2']);self.assertEqual(control.targets('2'),['2'])
 def test_second_enable_and_disable_preserves_first(self):
  control.mark(True,'2');self.assertEqual(json.loads(self.path.read_text())['wake_stations'],['1','2'])
  control.mark(False,'2');self.assertEqual(json.loads(self.path.read_text())['wake_stations'],['1'])
  self.assertEqual(control.targets(),['1','2'],'stop must not erase configured startup targets')
 def test_legacy_config_still_defaults_to_first(self):
  self.path.write_text(json.dumps({'station':'1','wake_stations':['1']}));self.assertEqual(control.targets(),['1'])
 def test_active_second_is_enabled_without_restarting_first(self):
  class Connection:
   def __init__(self,*a,**k):pass
   def request(self,*a,**k):pass
   def getresponse(self):return self
   def read(self,*a):return b'{"armed":true}'
   def close(self):pass
  with patch.object(control.http.client,'HTTPConnection',Connection),patch.object(control,'ssh',side_effect=['active','']) as ssh:
   control.enable_station('2')
  self.assertTrue(all(c.args[0]['id']=='2' for c in ssh.call_args_list))
  self.assertIn('printf 2 >',ssh.call_args_list[1].args[1])

if __name__=='__main__':unittest.main()
