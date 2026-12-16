"""Проверка подписи, времени, nonce и актуальности API-ключа."""

from contextlib import contextmanager
from dataclasses import dataclass
import hmac
import re
import time

from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from signature import WINDOW_MS, make_signature

bearer = HTTPBearer(auto_error=False, description="MD5-подпись запроса (не сам API-ключ)")


@dataclass(frozen=True)
class Session:
    user_id: int
    api_key: str


class RequestAuthenticator:
    def __init__(self, storage):
        self.storage = storage
        # Хранятся только nonce принятых подписей, до окончания периода их действия.
        self.used_nonces = {}

    async def verify(
        self,
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
        timestamp: str | None = Header(None, alias="X-Timestamp"),
        nonce: str | None = Header(None, alias="X-Nonce"),
    ) -> Session:
        if not credentials or not timestamp or not nonce:
            raise HTTPException(401, "Необходимы Authorization, X-Timestamp и X-Nonce")
        signature = credentials.credentials
        if (
            credentials.scheme.lower() != "bearer"
            or not re.fullmatch(r"[0-9a-fA-F]{32}", signature)
            or not re.fullmatch(r"[0-9]{1,16}", timestamp)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", nonce)
        ):
            raise HTTPException(401, "Некорректные данные подписи")
        sent_at = int(timestamp)
        if abs(time.time_ns() // 1_000_000 - sent_at) > WINDOW_MS:
            raise HTTPException(401, "Запрос просрочен или время запроса некорректно")
        try:
            body = (await request.body()).decode("utf-8")
            query = request.scope["query_string"].decode("ascii")
        except UnicodeError:
            raise HTTPException(400, "Некорректная кодировка запроса") from None
        with self.storage.lock:
            now = time.time_ns() // 1_000_000
            if abs(now - sent_at) > WINDOW_MS:
                raise HTTPException(401, "Запрос просрочен или время запроса некорректно")
            # Отсеиваем истёкшие nonce. Время хранится в миллисекундах.
            self.used_nonces = {
                item: expiry for item, expiry in self.used_nonces.items() if expiry >= now
            }
            for user in self.storage.records("users"):
                api_key = user.get("api_key")
                if not api_key:
                    continue
                expected = make_signature(
                    request.method, request.url.path, query, body, timestamp, nonce, api_key
                )
                if hmac.compare_digest(expected, signature.lower()):
                    nonce_id = (user["id"], nonce)
                    if nonce_id in self.used_nonces:
                        raise HTTPException(401, "Повторный запрос")
                    self.used_nonces[nonce_id] = sent_at + WINDOW_MS
                    return Session(user["id"], api_key)
        raise HTTPException(401, "Недействительная подпись или API-ключ")

    @contextmanager
    def active(self, session: Session):
        """Повторная проверка ключа под блокировкой перед выполнением операции."""
        with self.storage.lock:
            for user in self.storage.records("users"):
                if user["id"] == session.user_id:
                    current_key = user.get("api_key")
                    if current_key and hmac.compare_digest(current_key, session.api_key):
                        yield user
                        return
                    break
            raise HTTPException(401, "Сеанс завершён. Выполните вход заново")
