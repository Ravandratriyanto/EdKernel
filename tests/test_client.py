import sys, types, pytest 
from core.llm import client 
from core.llm.client import LLMText
#**kwargs means "accept any keyword arguments, and put them in a dict."
class _FakeGroq:
    last = None 
    def __init__(self, **kwargs):
        self.kwargs = kwargs 
        self.sent = None 
        _FakeGroq.last = self
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create))

        def _create(self, **kwargs):
        self.sent = kwargs
        msg = types.SimpleNamespace(content='Hello!')
        usage = types.SimpleNamespace(prompt_tokens=12, completion_tokens=3)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)], usage=usage)
