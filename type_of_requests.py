"""Объектно-ориентированный HTTP-клиент и управление сеансом."""

import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from error_functions import ApiError
from signature import make_signature, serialize_json


class ApiClient:
    def __init__(self, base_url="http://127.0.0.1:8000", timeout=15):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.login_name = None
        self.api_key = None

    @property
    def authenticated(self):
        return self.api_key is not None

    def clear_session(self):
        self.login_name = None
        self.api_key = None

    def request(self, method, path, data=None, signed=True):
        url = self.base_url + path
        parts = urlsplit(url)
        body = "" if data is None else serialize_json(data)
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
        if signed:
            if not self.authenticated:
                raise ApiError("Сначала выполните вход")
            timestamp = str(time.time_ns() // 1_000_000)
            nonce = str(uuid4())
            signature = make_signature(
                method, parts.path, parts.query, body, timestamp, nonce, self.api_key
            )
            headers.update({
                "Authorization": "Bearer " + signature,
                "X-Timestamp": timestamp,
                "X-Nonce": nonce,
            })
        request = Request(
            url, data=None if data is None else body.encode("utf-8"),
            headers=headers, method=method.upper(),
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                content = response.read()
                return json.loads(content) if content else None
        except HTTPError as error:
            try:
                detail = json.loads(error.read()).get("detail", "Ошибка сервера")
                if isinstance(detail, list):
                    detail = "; ".join(str(item.get("msg", item)) if isinstance(item, dict) else str(item)
                                       for item in detail)
            except (ValueError, UnicodeError, AttributeError):
                detail = "Ошибка сервера"
            if signed and error.code == 401:
                self.clear_session()
            raise ApiError(f"HTTP {error.code}: {detail}", error.code) from None
        except (URLError, TimeoutError, OSError):
            raise ApiError("Сервер недоступен. Проверьте запуск run.py и соединение") from None
        except (ValueError, UnicodeError):
            raise ApiError("Сервер вернул некорректный ответ") from None

    def register(self, login, password):
        return self.request("POST", "/api/auth/register", {"login": login, "password": password}, signed=False)

    def login(self, login, password):
        response = self.request("POST", "/api/auth/login", {"login": login, "password": password}, signed=False)
        self.login_name = response["login"]
        self.api_key = response["api_key"]
        return response

    def change_password(self, old_password, new_password):
        response = self.request("PATCH", "/api/auth/password", {
            "old_password": old_password, "new_password": new_password,
        })
        self.clear_session()
        return response

    def logout(self):
        if self.authenticated:
            self.request("POST", "/api/auth/logout")
        self.clear_session()

    def create_text(self, text):
        return self.request("POST", "/api/texts", {"text": text})

    def list_texts(self, kind=None):
        path = "/api/texts" if kind is None else "/api/texts?type=" + kind
        return self.request("GET", path)["texts"]

    def get_text(self, text_id):
        return self.request("GET", f"/api/texts/{text_id}")

    def change_text(self, text_id, text):
        return self.request("PATCH", f"/api/texts/{text_id}", {"text": text})

    def delete_text(self, text_id):
        return self.request("DELETE", f"/api/texts/{text_id}")

    def cipher(self, action, key, *, text=None, text_id=None):
        if action not in ("encrypt", "decrypt") or (text is None) == (text_id is None):
            raise ValueError("Укажите корректное действие и один источник текста")
        data = {"key": key}
        if text_id is None:
            data["text"] = text
        else:
            data["text_id"] = text_id
        return self.request("POST", f"/api/texts/{action}", data)

    def get_history(self):
        return self.request("GET", "/api/history")["history"]

    def clear_history(self):
        return self.request("DELETE", "/api/history")
