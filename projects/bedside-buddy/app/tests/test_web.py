import http.client,json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from server import Handler,HTTPServer,companion_for,initialize
from backend import Backend

class WebTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); path=Path(self.tmp.name)/'ui.sqlite'
  initialize(path,'test-password-123')
  self.http=HTTPServer(('127.0.0.1',0),Handler)
  self.worker=threading.Thread(target=self.run_server,args=(path,),daemon=True);self.worker.start()
  self.cookie=''
 def run_server(self,path):
  self.http.backend=Backend(path);self.ready=True
  try:self.http.serve_forever(poll_interval=.01)
  finally:self.http.backend.close()
 def tearDown(self):
  self.http.shutdown();self.worker.join();self.http.server_close();self.tmp.cleanup()
 def call(self,path,data,origin=True):
  c=http.client.HTTPConnection('127.0.0.1',self.http.server_port)
  headers={'Content-Type':'application/json','X-Buddy-Request':'1','Cookie':self.cookie}
  if origin:headers['Origin']=f'http://127.0.0.1:{self.http.server_port}'
  c.request('POST','/api/'+path,json.dumps(data),headers);r=c.getresponse();body=json.loads(r.read());cookie=r.getheader('Set-Cookie')
  if cookie:self.cookie=cookie.split(';')[0]
  code=r.status;c.close();return code,body
 def login(self,uid):self.assertEqual(self.call('login',{'username':uid,'password':'test-password-123'})[0],200)
 def test_patient_staff_roundtrip(self):
  self.login('patient-demo')
  status,data=self.call('request',{'text':'Demo blanket','priority':'routine','patient_id':'100002'})
  self.assertEqual(status,200);rid=data['data']['id']
  self.assertEqual(self.call('state',{})[1]['data']['requests'][0]['patient_id'],'100001')
  self.assertEqual(self.call('acknowledge',{'id':rid,'note':'fake'})[0],403)
  self.login('staff-demo');self.assertEqual(self.call('acknowledge',{'id':rid,'note':'Demo received','resolve':True})[0],200)
  self.assertEqual(self.call('state',{})[1]['data'][0]['status'],'resolved')
 def test_cloud_voice_requires_patient_and_returns_audio(self):
  from types import SimpleNamespace
  self.login('patient-demo')
  self.http.companion=SimpleNamespace(status=lambda:{'ai_available':True},key='test-key',clear=lambda token:None)
  with patch('server.synthesize_cloud_speech',return_value=b'demo audio') as synth:
   self.assertEqual(self.call('cloud-voice',{'text':'Hello','style':'invalid'})[0],400)
   conn=http.client.HTTPConnection('127.0.0.1',self.http.server_port)
   conn.request('POST','/api/cloud-voice',json.dumps({'text':'Hello','style':'story'}),{
    'Cookie':self.cookie,'Origin':f'http://127.0.0.1:{self.http.server_port}','X-Buddy-Request':'1',
   })
   response=conn.getresponse()
   self.assertEqual((response.status,response.getheader('Content-Type'),response.read()),(200,'audio/mpeg',b'demo audio'))
   conn.close()
   self.login('staff-demo')
   self.assertEqual(self.call('cloud-voice',{'text':'Hello','style':'story'})[0],403)
   synth.assert_called_once_with('Hello','story','test-key')

 def test_cloud_entertainment_requires_permission_and_falls_back(self):
  from companion import AIUnavailable
  self.login('patient-demo')
  request = {'kind': 'story', 'audience': 'adult', 'cloud': True}
  companion = companion_for(self.http)
  with patch.object(companion, 'generate_entertainment', return_value='A small garden grew.') as adapt:
   blocked = self.call('content', request)[1]['data']
   self.assertEqual(blocked['items'], [])
   adapt.assert_not_called()

   self.assertEqual(self.call('preference', {'key': 'entertainment_permission', 'value': 'yes'})[0], 200)
   status, response = self.call('content', request)
   self.assertEqual(status, 200)
   item, = response['data']['items']
   self.assertEqual((item['mode'], item['text']), ('ai', 'A small garden grew.'))
   adapt.assert_called_once_with('story', 'adult')
   self.assertIsNone(item['content_id'])

   adapt.side_effect = AIUnavailable('Offline')
   status, response = self.call('content', request)
   self.assertEqual(status, 200)
   self.assertEqual(response['data']['items'][0]['mode'], 'local')
   self.assertEqual(adapt.call_count, 2)

   self.login('staff-demo')
   self.assertEqual(self.call('content', request)[0], 403)
   self.assertEqual(adapt.call_count, 2)

 def test_music_routes_only_serve_bundled_tracks(self):
  for track in ('window-light', 'evening-ferry', 'small-sunday'):
   with self.subTest(track=track):
    conn = http.client.HTTPConnection('127.0.0.1', self.http.server_port)
    conn.request('GET', '/music/' + track + '.wav')
    response = conn.getresponse()
    audio = response.read()
    self.assertEqual((response.status, response.getheader('Content-Type')), (200, 'audio/wav'))
    self.assertEqual((audio[:4], audio[8:12]), (b'RIFF', b'WAVE'))
    self.assertGreater(len(audio), 44)
    conn.close()
  conn = http.client.HTTPConnection('127.0.0.1', self.http.server_port)
  conn.request('GET', '/music/../server.py')
  response = conn.getresponse()
  self.assertEqual(response.status, 404)
  response.read()
  conn.close()

 def test_room_preferences_roundtrip(self):
  choices={
   'room_temperature':'Warmer','room_lighting':'Soft lighting','room_noise':'Quiet',
   'room_daylight':'Partly open','room_privacy':'Closed when possible',
   'room_tv_music':'Off','room_rest':'Dim and quiet when possible','room_essentials':'Left side',
  }
  self.login('patient-demo')
  self.assertEqual(self.call('preference',{'key':'preferred_activity','value':'Reading'})[0],200)
  self.assertEqual(self.call('room-preferences',choices)[0],200)
  self.assertEqual(self.call('room-preferences',{**choices,'room_temperature':'Cooler','room_lighting':'Invalid'})[0],400)
  self.login('patient-demo')
  expected={'preferred_activity':'Reading',**choices}
  self.assertEqual(self.call('state',{})[1]['data']['preferences'],expected)
  self.login('staff-demo')
  self.assertEqual(self.call('staff-dashboard',{'patient_id':'100001'})[1]['data']['preferences'],expected)
  self.assertEqual(self.call('room-preferences',choices)[0],403)

 def test_family_revocation_and_projection(self):
  self.login('family-demo');self.assertEqual(self.call('state',{})[1]['data'],[])
  self.login('patient-demo');self.call('permission',{'family_id':'family-demo','granted':True})
  self.login('family-demo');self.assertEqual(self.call('state',{})[1]['data'],[])
  self.login('staff-demo');review=self.call('staff-dashboard',{'patient_id':'100001'})[1]['data']['permissions'][0]
  self.assertEqual(self.call('family-review',{'patient_id':'100001','family_id':'family-demo','decision':'approved','reason':'Demo identity verification completed','revision':review['revision']})[0],200)
  self.login('family-demo');self.assertEqual(set(self.call('state',{})[1]['data'][0]),{'id','name'})
  self.login('patient-demo');self.call('permission',{'family_id':'family-demo','granted':False})
  self.login('family-demo');self.assertEqual(self.call('state',{})[1]['data'],[])
 def test_family_updates_and_messages_require_current_approval(self):
  link={'patient_id':'100001','family_id':'family-demo'}
  def read():
   return self.call('family-communication',link)
  def post(channel,body,revision):
   return self.call('family-post',{**link,'channel':channel,'body':body,'revision':revision})[0]
  def approve():
   self.login('patient-demo')
   self.assertEqual(self.call('permission',{'family_id':'family-demo','granted':True})[0],200)
   self.login('family-demo')
   self.assertEqual(read()[0],403)
   self.login('staff-demo')
   grant=self.call('staff-dashboard',{'patient_id':'100001'})[1]['data']['permissions'][0]
   self.assertEqual(self.call('family-review',{**link,'decision':'approved','reason':'Demo consent confirmed','revision':grant['revision']})[0],200)
   return read()[1]['data']['revision']
  revision=approve()
  self.assertEqual(post('care','Alex had a restful afternoon.',revision),200)
  self.assertEqual(post('meal','Staff shared that lunch was delivered.',revision),200)
  self.assertEqual(post('patient','This channel is restricted.',revision),403)
  self.login('patient-demo')
  self.assertEqual(post('mood','Doing well',revision),200)
  self.assertEqual(post('meal','I had soup for lunch.',revision),200)
  self.assertEqual(post('meal','  ',revision),400)
  self.assertEqual(post('mood','Invalid mood',revision),400)
  self.assertEqual(post('patient','Thanks for thinking of me.',revision),200)
  self.assertEqual(post('care','Staff-only update.',revision),403)
  self.login('family-demo')
  channels=read()[1]['data']['channels']
  self.assertEqual(channels['mood'][0]['body'],'Doing well')
  self.assertEqual(
   [(entry['sender_role'],entry['body']) for entry in channels['meal']],
   [('patient','I had soup for lunch.'),('staff','Staff shared that lunch was delivered.')],
  )
  self.assertEqual(post('meal','Family cannot post meal notes.',revision),403)
  self.assertEqual(channels['care'][0]['body'],'Alex had a restful afternoon.')
  self.assertEqual(channels['patient'][0]['body'],'Thanks for thinking of me.')
  self.assertEqual(post('staff','When is the next update?',revision),200)
  self.assertEqual(post('patient','Thinking of you!',revision),200)
  self.assertEqual(post('care','Forged update',revision),403)
  self.assertEqual(self.call('family-communication',{**link,'patient_id':'100002'})[0],403)
  self.assertEqual(self.call('family-communication',{**link,'family_id':'other-family'})[0],403)
  self.login('staff-demo')
  self.assertEqual(set(read()[1]['data']['channels']),{'staff','care','meal','patient'})
  self.assertEqual(read()[1]['data']['channels']['staff'][0]['body'],'When is the next update?')
  self.assertEqual([entry['body'] for entry in read()[1]['data']['channels']['patient']],
                   ['Thinking of you!', 'Thanks for thinking of me.'])
  self.assertEqual(post('patient','Staff cannot post in this thread',revision),403)
  self.assertEqual(post('staff','We will share another update after lunch.',revision),200)
  self.login('patient-demo')
  self.assertEqual(set(read()[1]['data']['channels']),{'patient','mood','meal'})
  self.assertEqual(read()[1]['data']['channels']['patient'][0]['body'],'Thinking of you!')
  for i in range(31):
   self.assertEqual(post('patient',f'Patient message {i}',revision),200)
  self.assertEqual(len(read()[1]['data']['channels']['patient']),30)
  self.login('staff-demo')
  for i in range(31):
   self.assertEqual(post('staff',f'Staff message {i}',revision),200)
  staff_channels=read()[1]['data']['channels']
  self.assertEqual(len(staff_channels['patient']),33)
  self.assertEqual(len(staff_channels['staff']),33)
  self.assertEqual(staff_channels['patient'][-1]['body'],'Thanks for thinking of me.')
  self.assertEqual(staff_channels['staff'][-1]['body'],'When is the next update?')
  self.login('patient-demo')
  self.assertEqual(self.call('permission',{'family_id':'family-demo','granted':False})[0],200)
  self.login('family-demo')
  self.assertEqual(read()[0],403)
  self.assertEqual(post('patient','After withdrawal',revision),403)
  self.login('staff-demo')
  self.assertEqual(post('meal','After withdrawal',revision),403)
  self.assertEqual(read()[0],403)
  self.assertGreater(approve(),revision)
  self.login('family-demo')
  self.assertEqual(post('patient','Stale form',revision),403)
  self.assertTrue(all(not entries for entries in read()[1]['data']['channels'].values()))

 def test_origin_session_validation(self):
  self.assertEqual(self.call('login',{},False)[0],403)
  self.assertEqual(self.call('state',{})[0],403)
  self.login('patient-demo');self.assertEqual(self.call('request',{'text':'','priority':'routine'})[0],400)
  self.call('logout',{});self.assertEqual(self.call('state',{})[0],403)
 def test_static_and_unknown_routes(self):
  c=http.client.HTTPConnection('127.0.0.1',self.http.server_port)
  c.request('GET','/');r=c.getresponse();self.assertEqual(r.status,200);self.assertIn(b'Robot Companion',r.read());self.assertIsNotNone(r.getheader('Content-Security-Policy'));c.close()
  self.login('patient-demo');self.assertEqual(self.call('unknown',{})[0],404)

 def test_invalid_credentials_do_not_crash_server(self):
  for credentials in ({'username': [], 'password': 'test-password-123'}, {'username': 'patient-demo', 'password': None}):
   self.assertEqual(self.call('login',credentials)[0],400)
  self.login('patient-demo')
  self.assertEqual(self.call('state',{})[0],200)
 def test_invalid_setup_leaves_no_database(self):
  path=Path(self.tmp.name)/'invalid.sqlite'
  with self.assertRaises(ValueError):initialize(path,'short')
  self.assertFalse(path.exists())
 def test_chat_roles_search_and_no_automatic_request(self):
  self.login('staff-demo');self.assertEqual(self.call('chat',{'text':'hello'})[0],403)
  self.login('patient-demo')
  self.assertEqual(self.call('chat-status',{})[0],200)
  rows=self.call('knowledge',{'query':'garden'})[1]['data']
  self.assertTrue(rows)
  status,data=self.call('chat',{'text':'Please bring a blanket','cloud':False})
  self.assertEqual(status,200);self.assertTrue(data['data']['draft_request'])
  self.assertEqual(self.call('state',{})[1]['data']['requests'],[])
  self.assertEqual(self.call('chat-clear',{})[0],200)
  self.assertEqual(self.call('chat',{'text':None})[0],400)

 def test_staff_review_persists_chat_after_clear_and_logout(self):
  self.login('patient-demo')
  self.assertEqual(self.call('chat',{'text':'I enjoy the garden','cloud':False})[0],200)
  self.call('chat-clear',{});self.call('logout',{})
  self.login('staff-demo')
  code,result=self.call('staff-dashboard',{'patient_id':'100001'})
  self.assertEqual(code,200)
  kinds=[event['kind'] for event in result['data']['activity']]
  self.assertIn('chat_user',kinds);self.assertIn('chat_buddy',kinds);self.assertIn('chat_clear',kinds)
  self.assertIn('I enjoy the garden',json.dumps(result))
  self.assertEqual(self.call('staff-dashboard',{'patient_id':'100003'})[0],403)
  self.assertEqual(self.call('staff-dashboard',{'patient_id':[]})[0],400)
  self.login('family-demo');self.assertEqual(self.call('staff-dashboard',{'patient_id':'100001'})[0],403)

 def test_patient_navigation_saved_for_assigned_staff(self):
  self.login('patient-demo')
  self.assertEqual(self.call('dashboard-activity',{'kind':'navigation','question':'Where are notes?','answer':'Open Your notes.'})[0],200)
  self.assertEqual(self.call('dashboard-activity',{'kind':'chat_buddy','text':'Forged reply'})[0],400)
  self.login('staff-demo')
  result=self.call('staff-dashboard',{'patient_id':'100001'})[1]['data']
  self.assertEqual(result['activity'][0]['payload']['question'],'Where are notes?')

 def test_topic_catalog_requires_patient_and_selects_exact_article(self):
  self.login('family-demo');self.assertEqual(self.call('knowledge-topics',{})[0],403)
  self.login('staff-demo');self.assertEqual(self.call('knowledge-topics',{})[0],403)
  self.login('patient-demo')
  code,result=self.call('knowledge-topics',{})
  self.assertEqual(code,200);self.assertEqual(len(result['data']),36)
  reply=self.call('chat',{'text':'Tell me about a garden','cloud':False,'topic_id':'garden'})[1]['data']
  self.assertEqual(reply['sources'][0]['id'],'garden')
  self.assertEqual(self.call('chat',{'text':'Hello','topic_id':'missing'})[0],400)

 def test_local_transcription_is_patient_only_and_not_saved_as_chat(self):
  import base64
  from speech import LocalSpeech
  class Recognizer:
   def __init__(self,*args):pass
   def AcceptWaveform(self,chunk):return False
   def FinalResult(self):return json.dumps({'text':'let us talk about music'})
  self.http.speech=LocalSpeech(model=object(),recognizer_factory=Recognizer)
  audio=base64.b64encode(bytes(16000)).decode()
  self.login('family-demo');self.assertEqual(self.call('transcribe',{'pcm':audio,'sample_rate':16000})[0],403)
  self.login('staff-demo');self.assertEqual(self.call('speech-status',{})[0],403)
  self.login('patient-demo');self.assertTrue(self.call('speech-status',{})[1]['data']['available'])
  status,result=self.call('transcribe',{'pcm':audio,'sample_rate':16000})
  self.assertEqual(status,200);self.assertEqual(result['data']['text'],'let us talk about music')
  self.assertEqual(self.call('transcribe',{'pcm':audio,'sample_rate':48000})[0],400)
  self.login('staff-demo');events=self.call('staff-dashboard',{'patient_id':'100001'})[1]['data']['activity']
  self.assertFalse(any(event['kind'] in ('chat_user','chat_buddy') for event in events))
