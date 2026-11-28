"""Thin JSON-schema chat client for the local Qwen3-4B reader (llama.cpp or Ollama).

The model only ever receives untrusted source text as data and must answer in a
strict JSON schema. Every caller validates the reply against the source again.
"""
from __future__ import annotations

import json
import os
import time
from threading import Lock

import httpx

from src.nlp.reader import endpoint, status as reader_status

_lock = Lock()
MODEL = lambda: os.environ.get('LOCAL_MODEL_NAME', 'Qwen3-4B-Q4_K_M')
PROVIDER = lambda: os.environ.get('LOCAL_MODEL_PROVIDER', 'llamacpp')


class ModelUnavailable(RuntimeError):
    pass


def available() -> bool:
    return bool(reader_status().get('available'))


def chat_json(system: str, user: str, schema: dict, *, max_tokens: int = 900, timeout: float = 240) -> tuple[dict, float]:
    """Return (parsed JSON, elapsed seconds). Raises ModelUnavailable on transport failure."""
    messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]
    if PROVIDER() == 'ollama':
        body = {'model': MODEL(), 'messages': messages, 'format': schema, 'stream': False, 'think': False,
                'options': {'temperature': 0, 'num_predict': max_tokens, 'num_ctx': 8192}}
        path = '/api/chat'
    else:
        body = {'model': MODEL(), 'messages': messages, 'temperature': 0, 'max_tokens': max_tokens,
                'response_format': {'type': 'json_schema', 'json_schema': {'name': 'answer', 'strict': True, 'schema': schema}},
                'chat_template_kwargs': {'enable_thinking': False}}
        path = '/v1/chat/completions'
    started = time.monotonic()
    with _lock:
        try:
            with httpx.Client(timeout=timeout, trust_env=False) as client:
                response = client.post(endpoint() + path, json=body)
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise ModelUnavailable(type(error).__name__) from error
    raw = data['message']['content'] if PROVIDER() == 'ollama' else data['choices'][0]['message']['content']
    return json.loads(raw), round(time.monotonic() - started, 2)
