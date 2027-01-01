import unittest
from unittest.mock import patch
from nick.providers.gemini import GeminiProvider, ProviderError

class FakeResponse:
    def __init__(self,payload): self.payload=payload
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def read(self):
        import json
        return json.dumps(self.payload).encode()

class GeminiDeadlineTests(unittest.TestCase):
    def test_request_timeout_uses_remaining_generation_time(self):
        provider=GeminiProvider("fake","model",request_timeout_seconds=80,generation_timeout_seconds=12)
        payload={"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}
        observed=[]
        with patch("nick.providers.gemini.urllib.request.urlopen",side_effect=lambda req,timeout: observed.append(timeout) or FakeResponse(payload)):
            self.assertEqual(provider.generate("prompt"),"ok")
        self.assertEqual(len(observed),1)
        self.assertLessEqual(observed[0],12)
        self.assertGreater(observed[0],0)

    def test_expired_deadline_is_rejected_before_http(self):
        provider=GeminiProvider("fake","model")
        with self.assertRaisesRegex(ProviderError,"deadline exceeded"):
            provider._request({},deadline=0)

    def test_timeout_configuration_is_validated(self):
        with self.assertRaises(ValueError): GeminiProvider("key","model",request_timeout_seconds=181)
        with self.assertRaises(ValueError): GeminiProvider("key","model",generation_timeout_seconds=271)

    def test_tool_callback_is_not_started_after_expired_deadline(self):
        provider=GeminiProvider("fake","model")
        called=[]
        with patch.object(provider,"_new_deadline",return_value=0):
            with self.assertRaisesRegex(ProviderError,"deadline exceeded"):
                provider.generate_with_tools("prompt",[{"name":"noop"}],lambda *args: called.append(True))
        self.assertEqual(called,[])

if __name__=="__main__": unittest.main()
