"""REST API сервиса «Шифр Гронсфельда»."""

from datetime import datetime, timezone
import hashlib
import hmac
import os
from pathlib import Path
import secrets

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse

from additional_functions import JsonStorage, StorageError
from authorization import RequestAuthenticator, Session
from models import ChangePasswordRequest, CipherRequest, TextRequest, TextType, User
from password_verification import complex_password
from text_functions import gronsfeld_decrypt, gronsfeld_encrypt


def password_hash(password):
    # Сохранён SHA-256 из исходной учебной реализации.
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_app(data_dir=None):
    root = data_dir if data_dir is not None else os.environ.get(
        "GRONSFELD_DATA_DIR", Path(__file__).resolve().parent / "data"
    )
    storage = JsonStorage(root)
    authenticator = RequestAuthenticator(storage)
    app = FastAPI(title="Шифр Гронсфельда", version="2.0")
    app.state.storage = storage
    app.state.authenticator = authenticator

    @app.exception_handler(StorageError)
    async def storage_error(request, error):
        return JSONResponse(status_code=503, content={"detail": "Ошибка файлового хранилища"})

    def record_history(user, action, **details):
        storage.insert("history", {
            "user_id": user["id"],
            "login": user["login"],
            "action": action,
            "details": details,
            "created_at": now_iso(),
        })

    def find_user(login):
        return next(
            (record for record in storage.records("users")
             if record["login"].casefold() == login.casefold()),
            None,
        )

    def find_text(text_id, user_id):
        for record in storage.records("texts"):
            if record["id"] == text_id and record["user_id"] == user_id:
                return record
        # Чужой объект неотличим от несуществующего.
        raise HTTPException(404, "Текст не найден")

    def public_text(record):
        return {key: record[key] for key in ("id", "type", "content", "created_at")}

    def save_text(user, kind, content):
        return storage.insert("texts", {
            "user_id": user["id"],
            "type": kind,
            "content": content,
            "created_at": now_iso(),
        })

    @app.post("/api/auth/register", status_code=201)
    def register(data: User):
        with storage.lock:
            if not complex_password(data.password):
                raise HTTPException(400, "Пароль: 10–128 символов, буквы, цифры и спецсимвол")
            if find_user(data.login) is not None:
                raise HTTPException(409, "Пользователь уже существует")
            user = storage.insert("users", {
                "login": data.login,
                "password_hash": password_hash(data.password),
                "api_key": None,
            })
            record_history(user, "registration")
            return {"id": user["id"], "login": user["login"], "message": "Регистрация успешна"}

    @app.post("/api/auth/login")
    def login(data: User):
        with storage.lock:
            user = find_user(data.login)
            if user is None or not hmac.compare_digest(user["password_hash"], password_hash(data.password)):
                raise HTTPException(401, "Неверный логин или пароль")
            # Один активный API-ключ на пользователя. Прежний больше не действует.
            user["api_key"] = secrets.token_hex(32)
            storage.replace("users", user)
            record_history(user, "login")
            return {
                "message": "Авторизация успешна",
                "login": user["login"],
                "api_key": user["api_key"],
                "signature_algorithm": "MD5",
            }

    @app.patch("/api/auth/password")
    def change_password(data: ChangePasswordRequest, session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            if not hmac.compare_digest(user["password_hash"], password_hash(data.old_password)):
                raise HTTPException(400, "Неверный старый пароль")
            if data.old_password == data.new_password:
                raise HTTPException(400, "Новый пароль совпадает со старым")
            if not complex_password(data.new_password):
                raise HTTPException(400, "Пароль: 10–128 символов, буквы, цифры и спецсимвол")
            user["password_hash"] = password_hash(data.new_password)
            user["api_key"] = None
            storage.replace("users", user)
            record_history(user, "change_password")
            return {"message": "Пароль изменён. Войдите заново"}

    @app.post("/api/auth/logout", status_code=204)
    def logout(session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            user["api_key"] = None
            storage.replace("users", user)
            record_history(user, "logout")
            return Response(status_code=204)

    @app.post("/api/texts", status_code=201)
    def create_text(data: TextRequest, session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            if not data.text.strip():
                raise HTTPException(400, "Текст не может быть пустым")
            record = save_text(user, "user_text", data.text)
            record_history(user, "create_text", text_id=record["id"])
            return public_text(record)

    @app.get("/api/texts")
    def list_texts(
        type: TextType | None = Query(None),
        session: Session = Depends(authenticator.verify),
    ):
        with authenticator.active(session) as user:
            records = [
                public_text(record) for record in storage.records("texts")
                if record["user_id"] == user["id"] and (type is None or record["type"] == type)
            ]
            record_history(user, "list_texts", type=type)
            return {"texts": records, "total": len(records)}

    def cipher(data, user, operation, kind, action):
        if data.text_id is None:
            original = data.text
        else:
            original = find_text(data.text_id, user["id"])["content"]
        result = operation(original, data.key)
        record = save_text(user, kind, result)
        # Не сохраняем ключ шифрования или содержимое текста в журнале.
        record_history(user, action, source_id=data.text_id, result_id=record["id"])
        return public_text(record)

    @app.post("/api/texts/encrypt", status_code=201)
    def encrypt(data: CipherRequest, session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            return cipher(data, user, gronsfeld_encrypt, "encrypted_text", "encrypt")

    @app.post("/api/texts/decrypt", status_code=201)
    def decrypt(data: CipherRequest, session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            return cipher(data, user, gronsfeld_decrypt, "decrypted_text", "decrypt")

    @app.get("/api/texts/{text_id}")
    def get_text(text_id: int, session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            record = find_text(text_id, user["id"])
            record_history(user, "get_text", text_id=text_id)
            return public_text(record)

    @app.patch("/api/texts/{text_id}")
    def change_text(text_id: int, data: TextRequest, session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            record = find_text(text_id, user["id"])
            if record["type"] != "user_text":
                raise HTTPException(400, "Редактировать можно только исходные тексты")
            if not data.text.strip():
                raise HTTPException(400, "Новый текст не может быть пустым")
            record["content"] = data.text
            storage.replace("texts", record)
            record_history(user, "change_text", text_id=text_id)
            return public_text(record)

    @app.delete("/api/texts/{text_id}", status_code=204)
    def delete_text(text_id: int, session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            find_text(text_id, user["id"])
            storage.remove_where(
                "texts", lambda record: record["id"] == text_id and record["user_id"] == user["id"]
            )
            record_history(user, "delete_text", text_id=text_id)
            return Response(status_code=204)

    @app.get("/api/history")
    def get_history(session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            records = [
                record for record in storage.records("history") if record["user_id"] == user["id"]
            ]
            return {"history": records, "total": len(records)}

    @app.delete("/api/history", status_code=204)
    def clear_history(session: Session = Depends(authenticator.verify)):
        with authenticator.active(session) as user:
            storage.remove_where("history", lambda record: record["user_id"] == user["id"])
            return Response(status_code=204)

    return app


app = create_app()
