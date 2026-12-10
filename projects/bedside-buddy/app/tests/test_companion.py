import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from companion import Knowledge,Companion,AIUnavailable,openai_response,ROOT

class CompanionTests(unittest.TestCase):
 def setUp(self):
  self.k=Knowledge();self.k.load(ROOT/'knowledge/starter.json');self.calls=[]
  def provider(payload,key):
   self.calls.append((payload,key));return {'reply':'What do you enjoy about the garden?','draft_request':'','source_ids':['garden','made-up']}
  self.c=Companion(self.k,key='test-only',model='test-model',provider=provider)
 def tearDown(self):self.k.close()
 def test_search_and_safe_query(self):
  self.assertIn('garden',[x['id'] for x in self.k.search('gardening plants garden')])
  self.assertIsInstance(self.k.search('" OR * ); DROP TABLE knowledge;'),list)
  self.assertEqual(self.k.count(),36)
 def test_context_isolation_and_reset(self):
  self.c.chat('one','I enjoy gardening',True);self.c.chat('one','What about flowers?',True)
  self.assertIn('I enjoy gardening',json.dumps(self.calls[-1][0]['input']))
  self.c.chat('two','Hello',True)
  self.assertNotIn('I enjoy gardening',json.dumps(self.calls[-1][0]['input']))
  self.c.clear('one');self.c.chat('one','Hello',True)
  self.assertNotIn('I enjoy gardening',json.dumps(self.calls[-1][0]['input']))
 def test_no_storage_and_only_known_citations(self):
  reply=self.c.chat('one','garden plants',True)
  payload=self.calls[0][0]
  self.assertIs(payload['store'],False)
  self.assertEqual(payload['text']['format']['type'],'json_schema')
  self.assertNotIn('made-up',[x['id'] for x in reply['sources']])
  self.assertNotIn('tools',payload)
 def test_cloud_library_is_opt_in_and_returns_citations(self):
  def provider(payload, key):
   self.calls.append(payload)
   return {'reply':'Some herbs can grow indoors.', 'draft_request':'',
           'source_ids':[], 'file_sources':['Indoor herbs guide.pdf']}
  self.c.provider = provider
  with patch.dict('os.environ', {'BUDDY_KNOWLEDGE_STORE':'vs_test'}):
   self.c.chat('one', 'Tell me about herbs', False)
   self.assertEqual(self.calls, [])
   response = self.c.chat('one', 'Tell me about herbs', True)
  self.assertEqual(self.calls[0]['tools'][0]['vector_store_ids'], ['vs_test'])
  self.assertEqual(response['sources'], [{
      'title':'Indoor herbs guide.pdf', 'source':'Cloud reference collection'}])

 def test_adaptation_sends_only_the_library_seed_and_audience(self):
  self.c.chat('one', 'A private conversation', False)
  def provider(payload, key):
   self.calls.append(payload)
   return {'text':'A little kite danced on the breeze.'}
  self.c.provider = provider
  item = {'title':'Kite', 'text':'A blue kite took flight.', 'unrelated':'do not send'}
  reply = self.c.adapt_entertainment(item, 'story', 'adult')
  self.assertEqual(reply, 'A little kite danced on the breeze.')
  self.assertEqual(json.loads(self.calls[0]['input']), {
      'kind':'story', 'audience':'adult', 'title':'Kite', 'seed':item['text']})
  self.assertFalse(self.calls[0]['store'])
  self.c.provider = lambda *args: {'text':'x' * 451}
  with self.assertRaises(AIUnavailable):
   self.c.adapt_entertainment(item, 'joke', 'adult')

 def test_local_never_calls_provider(self):
  r=self.c.chat('one','garden plants',False)
  self.assertEqual(r['mode'],'local');self.assertEqual(self.calls,[])
 def test_missing_key_and_failed_provider_keep_history(self):
  c=Companion(self.k,key='',model='');self.assertFalse(c.status()['ai_available'])
  with self.assertRaises(AIUnavailable):c.chat('one','Hello',True)
  def fail(*args):raise AIUnavailable('Connection failed')
  self.c.provider=fail
  with self.assertRaises(AIUnavailable):self.c.chat('one','Hello',True)
  self.assertEqual(self.c.histories,{})
 def test_draft_is_only_returned(self):
  r=self.c.chat('one','Please bring a blanket',False)
  self.assertEqual(r['draft_request'],'Please bring a blanket')
  self.assertNotIn('request_id',r)
 def test_bounded_history_and_validation(self):
  for i in range(20):self.c.chat('one','hello',False)
  self.assertEqual(len(self.c.histories['one']),16)
  for text,cloud in [(None,True),('a'*1001,False),('hello','yes')]:
   with self.assertRaises(ValueError):self.c.chat('one',text,cloud)
 def test_import_validation_is_atomic_and_idempotent(self):
  n=self.k.count();self.k.load(ROOT/'knowledge/starter.json');self.assertEqual(self.k.count(),n)
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'bad.json';p.write_text(json.dumps([{'approved':False}]))
   with self.assertRaises(ValueError):self.k.load(p)
  self.assertEqual(self.k.count(),n)
 def test_provider_errors_hide_secrets(self):
  with patch('urllib.request.urlopen',side_effect=OSError('SECRET KEY')):
   with self.assertRaises(AIUnavailable) as e:openai_response({},'test-secret')
  self.assertNotIn('SECRET',str(e.exception))
 def test_cloud_errors_distinguish_quota_and_credentials(self):
  from io import BytesIO
  from urllib.error import HTTPError
  for status, code, expected in [
      (429, 'insufficient_quota', 'API billing'),
      (401, 'invalid_api_key', 'rejected the API key'),
      (404, 'model_not_found', 'configured model'),
  ]:
   body = BytesIO(json.dumps({'error':{'code':code,'message':'private text'}}).encode())
   error = HTTPError('https://api.openai.com/v1/responses', status, 'error', {}, body)
   with patch('urllib.request.urlopen', side_effect=error):
    with self.assertRaises(AIUnavailable) as caught:
     openai_response({}, 'test-secret')
   self.assertIn(expected, str(caught.exception))
   self.assertNotIn('private text', str(caught.exception))

 def test_tls_uses_macos_bundle_when_python_has_no_trust_paths(self):
  from types import SimpleNamespace
  from companion import openai_tls_context
  openai_tls_context.cache_clear()
  self.addCleanup(openai_tls_context.cache_clear)
  with patch('companion.sys.platform', 'darwin'), patch(
      'companion.ssl.get_default_verify_paths', return_value=SimpleNamespace(cafile=None,capath=None)
  ), patch('companion.Path.is_file', return_value=True), patch(
      'companion.ssl.create_default_context'
  ) as create:
   self.assertIs(openai_tls_context(), create.return_value)
   create.assert_called_once_with(cafile='/etc/ssl/cert.pem')


 def test_invalid_model_reply_does_not_enter_memory(self):
  self.c.provider=lambda *args:{'reply':1,'draft_request':'','source_ids':[]}
  with self.assertRaises(AIUnavailable):self.c.chat('one','Hello',True)
  self.assertEqual(self.c.histories,{})

 def test_obvious_urgent_message_is_not_a_routine_draft(self):
  r=self.c.chat('one','I have chest pain, please bring water',True)
  self.assertEqual(r['draft_request'],'');self.assertEqual(self.calls,[])
  self.assertIn('call button',r['reply'])

 def test_topic_catalog_and_selected_topic_reply(self):
  topics=self.k.topics()
  self.assertEqual(len(topics),36)
  self.assertEqual(set(topics[0]),{'id','title'})
  reply=self.c.chat('topic','Can we imagine a little garden together?',False,'garden')
  self.assertEqual(reply['sources'][0]['id'],'garden')
  self.assertIn(self.k.article('garden')['body'],reply['reply'])
  self.assertEqual(self.calls,[])

 def test_selected_topic_does_not_override_urgent_message(self):
  reply=self.c.chat('topic','I have chest pain',False,'garden')
  self.assertIn('call button',reply['reply'])
  self.assertEqual(reply['draft_request'],'')

 def test_unknown_or_malformed_topic_is_rejected(self):
  for topic in ['unknown',[],1]:
   with self.assertRaises(ValueError):self.c.chat('topic','Hello',False,topic)
  self.assertEqual(self.c.histories,{})
