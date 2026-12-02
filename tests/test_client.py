"""core/llm/client.py — the one place every model call goes through. Free: Groq is faked."""
import sys
import types

import pytest

from core.llm import client
from core.llm.client import LLMText


class _FakeGroq:
    """Stands in for groq.Groq: records how it was built and what it was sent."""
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


@pytest.fixture
def fake_groq(monkeypatch):
    # client.py does `from groq import Groq` inside the function, so whatever
    # sits in sys.modules['groq'] is what it gets.
    _FakeGroq.last = None
    monkeypatch.setitem(sys.modules, 'groq', types.SimpleNamespace(Groq=_FakeGroq))
    return _FakeGroq


def test_llm_text_is_a_string_that_carries_token_counts():
    t = LLMText('hi', {'prompt': 5, 'completion': 1})
    assert t == 'hi' and isinstance(t, str)
    assert t.usage == {'prompt': 5, 'completion': 1}


def test_llm_text_turns_none_into_an_empty_string():
    t = LLMText(None)
    assert t == '' and t.usage == {}


def test_groq_call_has_a_timeout_and_no_hidden_retries(fake_groq):
    # The SDK default is 600s with 2 silent retries: one stuck call hung for 30 minutes.
    client.chat([{'role': 'user', 'content': 'hi'}], model='m', provider='groq', api_key='k')
    assert fake_groq.last.kwargs['timeout'] == 60.0
    assert fake_groq.last.kwargs['max_retries'] == 0


def test_groq_gets_only_role_and_content(fake_groq):
    msgs = [{'role': 'user', 'content': 'hi', 'images': ['abc'], 'ts': 1}]
    client.chat(msgs, model='m', provider='groq', api_key='k')
    assert fake_groq.last.sent['messages'] == [{'role': 'user', 'content': 'hi'}]


def test_groq_calls_default_to_temperature_zero(fake_groq):
    client.chat([{'role': 'user', 'content': 'hi'}], model='m', provider='groq', api_key='k')
    assert fake_groq.last.sent['temperature'] == 0.0


def test_groq_reply_comes_back_with_its_token_counts(fake_groq):
    out = client.generate('hi', model='m', provider='groq', api_key='k')
    assert out == 'Hello!'
    assert out.usage == {'prompt': 12, 'completion': 3}


def test_audio_over_25mb_is_refused_before_any_upload(tmp_path, fake_groq):
    big = tmp_path / 'big.mp3'
    with open(big, 'wb') as f:
        f.truncate(client.MAX_AUDIO_BYTES + 1)     # a 25MB+ file without writing 25MB
    with pytest.raises(ValueError):
        client.transcribe_audio(str(big), api_key='k')
    assert fake_groq.last is None                  # Groq was never even created
