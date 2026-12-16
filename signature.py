"""Единый учебный протокол MD5-подписи для клиента и сервера."""

import hashlib
import json

WINDOW_MS = 300_000


def serialize_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def make_signature(method, path, query, body, timestamp, nonce, api_key):
    """Подписываются именно передаваемые тело и строка параметров запроса."""
    fields = [method.upper(), path, query, body, timestamp, nonce]
    message = serialize_json(fields) + api_key
    return hashlib.md5(message.encode("utf-8")).hexdigest()
