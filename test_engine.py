import json,tempfile,unittest,os
from pathlib import Path
from PIL import Image
import engine
class EngineTests(unittest.TestCase):
 def setUp(self):
  self.story={'title':'A strange fact about space','character':'Original adult astronaut in navy jumpsuit with teal patch.','description':'A fact-backed original animated explainer.','scenes':[{'line':f'{i+1} A surprising observation unfolds when a curious astronaut looks around the station.', 'visual':f'Shot number {i} showing an original animated astronaut from a unique cinematic angle.', 'motion':['push','pull','left','right'][i%4],'setting':'test room','actors':[{'start':[.4,.8],'end':[.6,.8],'height':.30,'action':'walk','expression':'happy'}],'prop':'none','prop_at':[.5,.5],'prop_size':.1,'prop_motion':'still'} for i in range(6)],'topic_id':'test-topic','source':'https://www.nasa.gov'}
 def test_validate(self):self.assertIs(engine.validate(self.story),self.story)
 def test_no_repeat(self):
  self.story['scenes'][1]['visual']=self.story['scenes'][0]['visual']
  with self.assertRaises(ValueError):engine.validate(self.story)
 def test_mutated_source_instruction(self):
  self.story['scenes'][0]['visual']='Peter Griffin flies inside a spaceship, deliberately copying an existing television character.'
  with self.assertRaises(ValueError):engine.validate(self.story)
 def test_topic(self):
  self.assertEqual(engine.choose_topic([])['id'],'ice-melting-bet')
  self.assertNotEqual(engine.choose_topic(['ice-melting-bet'])['id'],'ice-melting-bet')
 def test_moving_rig(self):
  bg=Image.new('RGBA',(720,1280),'#456480');shot=self.story['scenes'][0]
  a=engine.stickman.frame(bg,shot,0);b=engine.stickman.frame(bg,shot,.7)
  self.assertNotEqual(a.tobytes(),b.tobytes())
 def test_new_performance_actions(self):
  bg=Image.new('RGBA',(720,1280),'#8AA0B4');scene=self.story['scenes'][0]
  for action in ('reach','shrug','facepalm','inspect','stumble','celebrate'):
   scene['actors'][0].update(action=action,expression='excited')
   a=engine.stickman.frame(bg,scene,0,4.0);b=engine.stickman.frame(bg,scene,.42,4.0)
   self.assertEqual(b.size,(720,1280))
   self.assertNotEqual(a.tobytes(),b.tobytes(),action)
 def test_head_lighting(self):
  a=engine.stickman.shaded_head()
  self.assertEqual(a.getpixel((0,0))[3],0)
  self.assertNotEqual(a.getpixel((85,85)),a.getpixel((195,195)))
 def test_multipart(self):
  b,ct=engine.multipart({'prompt':'test','width':768},b'abc')
  self.assertIn(b'name="input_image_0"',b);self.assertIn(b'abc',b);self.assertTrue(ct.startswith('multipart/form-data; boundary='))
 def test_captions(self):
  with tempfile.TemporaryDirectory() as p:
   path=Path(p)/'captions.ass';engine.caption_ass(self.story['scenes'],[4]*6,path)
   self.assertIn('Dialogue:',path.read_text());self.assertIn('0:00:24.00',path.read_text())
if __name__=='__main__':unittest.main()
