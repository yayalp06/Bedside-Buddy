import base64,json,unittest
from speech import LocalSpeech,SpeechUnavailable,MAX_ENCODED_BYTES

class Recognizer:
    def __init__(self,model,rate):self.received=[]
    def AcceptWaveform(self,chunk):self.received.append(chunk);return False
    def FinalResult(self):return json.dumps({'text':'buddy let us talk about music'})

class SpeechTests(unittest.TestCase):
    def setUp(self):self.engine=LocalSpeech(model=object(),recognizer_factory=Recognizer);self.audio=base64.b64encode(bytes(16000)).decode()
    def test_not_configured_has_no_remote_fallback(self):
        engine=LocalSpeech();self.assertFalse(engine.status()['available']);self.assertFalse(engine.status()['cloud_fallback'])
        with self.assertRaises(SpeechUnavailable):engine.transcribe(self.audio,16000)
    def test_pcm_transcription_is_a_draft_and_audio_not_saved(self):
        result=self.engine.transcribe(self.audio,16000)
        self.assertEqual(result['text'],'buddy let us talk about music');self.assertFalse(result['audio_saved'])
        self.assertEqual(result['engine'],'local-offline')
    def test_malformed_oversize_and_wrong_audio_are_rejected(self):
        for encoded,rate in [('bad!',16000),('',16000),('a'*(MAX_ENCODED_BYTES+1),16000),(self.audio,48000),(self.audio,True),(base64.b64encode(bytes(3201)).decode(),16000),(base64.b64encode(bytes(32)).decode(),16000)]:
            with self.assertRaises(ValueError):self.engine.transcribe(encoded,rate)
    def test_engine_failure_does_not_expose_internal_details(self):
        def bad(*args):raise RuntimeError('internal secret path')
        engine=LocalSpeech(model=object(),recognizer_factory=bad)
        with self.assertRaises(SpeechUnavailable) as caught:engine.transcribe(self.audio,16000)
        self.assertNotIn('secret',str(caught.exception))
