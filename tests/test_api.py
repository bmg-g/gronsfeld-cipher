import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from additional_functions import JsonStorage, StorageError
from server import create_app
from signature import serialize_json

CREDENTIALS = {"login": "TestUser", "password": "Course123!"}
SECOND = {"login": "OtherUser", "password": "Another123!"}


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = create_app(self.directory.name)
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)

    def register(self, data=CREDENTIALS):
        response = self.client.post("/api/auth/register", json=data)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def login(self, data=CREDENTIALS):
        response = self.client.post("/api/auth/login", json=data)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["api_key"]), 64)
        return response.json()["api_key"]

    def session(self, data=CREDENTIALS):
        self.register(data)
        return self.login(data)

    @staticmethod
    def signed(method, path, key, data=None, timestamp=None, nonce=None):
        body = "" if data is None else serialize_json(data)
        timestamp = str(time.time_ns() // 1_000_000) if timestamp is None else str(timestamp)
        nonce = str(uuid4()) if nonce is None else nonce
        route, _, query = path.partition("?")
        # Независимый расчёт формата подписи — протокол проверяется не только общей функцией.
        signed_text = json.dumps(
            [method.upper(), route, query, body, timestamp, nonce],
            ensure_ascii=False, separators=(",", ":"),
        ) + key
        signature = hashlib.md5(signed_text.encode("utf-8")).hexdigest()
        return {
            "Authorization": "Bearer " + signature,
            "X-Timestamp": timestamp,
            "X-Nonce": nonce,
            "Content-Type": "application/json",
        }, body.encode("utf-8")

    def request(self, method, path, key, data=None, **options):
        headers, content = self.signed(method, path, key, data, **options)
        return self.client.request(method, path, content=content, headers=headers)

    def create_text(self, key, content="Исходный текст"):
        response = self.request("POST", "/api/texts", key, {"text": content})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def test_registration(self):
        result = self.register()
        self.assertEqual(result["login"], CREDENTIALS["login"])
        self.assertNotIn("api_key", result)
        users = self.app.state.storage.records("users")
        self.assertIsNone(users[0]["api_key"])
        self.assertNotEqual(users[0]["password_hash"], CREDENTIALS["password"])

    def test_duplicate_login_case_insensitive(self):
        self.register()
        self.assertEqual(self.client.post("/api/auth/register", json={
            **CREDENTIALS, "login": "testuser",
        }).status_code, 409)

    def test_weak_password(self):
        self.assertEqual(self.client.post("/api/auth/register", json={
            **CREDENTIALS, "password": "abc",
        }).status_code, 400)

    def test_invalid_login(self):
        self.assertEqual(self.client.post("/api/auth/register", json={
            **CREDENTIALS, "login": "../bad",
        }).status_code, 422)

    def test_wrong_password(self):
        self.register()
        self.assertEqual(self.client.post("/api/auth/login", json={
            **CREDENTIALS, "password": "Wrong123!",
        }).status_code, 401)

    def test_login_rotates_key(self):
        old_key = self.session()
        new_key = self.login()
        self.assertNotEqual(old_key, new_key)
        self.assertEqual(self.request("GET", "/api/texts", old_key).status_code, 401)
        self.assertEqual(self.request("GET", "/api/texts", new_key).status_code, 200)

    def test_login_after_logout(self):
        old_key = self.session()
        self.assertEqual(self.request("POST", "/api/auth/logout", old_key).status_code, 204)
        new_key = self.login()
        self.assertNotEqual(old_key, new_key)
        self.assertEqual(self.request("GET", "/api/texts", new_key).status_code, 200)

    def test_logout_revokes_key(self):
        key = self.session()
        self.assertEqual(self.request("POST", "/api/auth/logout", key).status_code, 204)
        self.assertIsNone(self.app.state.storage.records("users")[0]["api_key"])
        self.assertEqual(self.request("GET", "/api/texts", key).status_code, 401)

    def test_password_change_revokes_key(self):
        key = self.session()
        result = self.request("PATCH", "/api/auth/password", key, {
            "old_password": CREDENTIALS["password"], "new_password": "NewPassword456!",
        })
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.request("GET", "/api/texts", key).status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json=CREDENTIALS).status_code, 401)
        self.login({**CREDENTIALS, "password": "NewPassword456!"})

    def test_wrong_old_password(self):
        key = self.session()
        response = self.request("PATCH", "/api/auth/password", key, {
            "old_password": "Wrong123!", "new_password": "NewPassword456!",
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.request("GET", "/api/texts", key).status_code, 200)

    def test_password_cannot_equal_old(self):
        key = self.session()
        response = self.request("PATCH", "/api/auth/password", key, {
            "old_password": CREDENTIALS["password"], "new_password": CREDENTIALS["password"],
        })
        self.assertEqual(response.status_code, 400)

    def test_missing_signature(self):
        self.assertEqual(self.client.get("/api/texts").status_code, 401)

    def test_missing_nonce(self):
        key = self.session()
        headers, body = self.signed("GET", "/api/texts", key)
        del headers["X-Nonce"]
        self.assertEqual(self.client.get("/api/texts", headers=headers).status_code, 401)

    def test_wrong_signature(self):
        self.session()
        self.assertEqual(self.request("GET", "/api/texts", "wrong_key").status_code, 401)

    def test_timestamp_too_old(self):
        key = self.session()
        timestamp = time.time_ns() // 1_000_000 - 301_000
        self.assertEqual(self.request("GET", "/api/texts", key, timestamp=timestamp).status_code, 401)

    def test_timestamp_too_far_in_future(self):
        key = self.session()
        timestamp = time.time_ns() // 1_000_000 + 301_000
        self.assertEqual(self.request("GET", "/api/texts", key, timestamp=timestamp).status_code, 401)

    def test_invalid_timestamp(self):
        key = self.session()
        self.assertEqual(self.request("GET", "/api/texts", key, timestamp="not-a-time").status_code, 401)

    def test_invalid_nonce(self):
        key = self.session()
        self.assertEqual(self.request("GET", "/api/texts", key, nonce="x" * 129).status_code, 401)

    def test_identical_request_rejected(self):
        key = self.session()
        headers, body = self.signed("POST", "/api/texts", key, {"text": "one"})
        first = self.client.post("/api/texts", headers=headers, content=body)
        second = self.client.post("/api/texts", headers=headers, content=body)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 401)
        self.assertEqual(second.json()["detail"], "Повторный запрос")
        self.assertEqual(len(self.app.state.storage.records("texts")), 1)

    def test_same_nonce_on_different_request_rejected(self):
        key = self.session()
        self.assertEqual(self.request("GET", "/api/texts", key, nonce="same-nonce").status_code, 200)
        self.assertEqual(self.request("GET", "/api/history", key, nonce="same-nonce").status_code, 401)

    def test_same_nonce_for_different_users_allowed(self):
        first = self.session()
        second = self.session(SECOND)
        self.assertEqual(self.request("GET", "/api/texts", first, nonce="shared").status_code, 200)
        self.assertEqual(self.request("GET", "/api/texts", second, nonce="shared").status_code, 200)

    def test_changed_body_rejected(self):
        key = self.session()
        headers, _ = self.signed("POST", "/api/texts", key, {"text": "original"})
        tampered = serialize_json({"text": "changed"}).encode("utf-8")
        self.assertEqual(self.client.post("/api/texts", headers=headers, content=tampered).status_code, 401)

    def test_changed_query_rejected(self):
        key = self.session()
        headers, _ = self.signed("GET", "/api/texts?type=user_text", key)
        self.assertEqual(self.client.get("/api/texts?type=encrypted_text", headers=headers).status_code, 401)

    def test_changed_method_rejected(self):
        key = self.session()
        headers, _ = self.signed("GET", "/api/history", key)
        self.assertEqual(self.client.delete("/api/history", headers=headers).status_code, 401)

    def test_changed_path_rejected(self):
        key = self.session()
        headers, _ = self.signed("GET", "/api/texts", key)
        self.assertEqual(self.client.get("/api/history", headers=headers).status_code, 401)

    def test_create_get_change_delete(self):
        key = self.session()
        text_id = self.create_text(key)
        path = f"/api/texts/{text_id}"
        self.assertEqual(self.request("GET", path, key).json()["content"], "Исходный текст")
        edited = self.request("PATCH", path, key, {"text": "Новый текст"})
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json()["id"], text_id)
        self.assertEqual(edited.json()["content"], "Новый текст")
        self.assertEqual(self.request("DELETE", path, key).status_code, 204)
        self.assertEqual(self.request("GET", path, key).status_code, 404)

    def test_id_not_reused(self):
        key = self.session()
        first = self.create_text(key)
        self.request("DELETE", f"/api/texts/{first}", key)
        self.assertGreater(self.create_text(key), first)

    def test_list_category_filter(self):
        key = self.session()
        text_id = self.create_text(key)
        encrypted = self.request("POST", "/api/texts/encrypt", key, {"text_id": text_id, "key": [1]})
        self.assertEqual(encrypted.status_code, 201)
        result = self.request("GET", "/api/texts?type=encrypted_text", key).json()
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["texts"][0]["id"], encrypted.json()["id"])
        self.assertEqual(self.request("GET", "/api/texts", key).json()["total"], 2)

    def test_cipher_by_id_roundtrip(self):
        key = self.session()
        source = "Привет, Hello! Ёж."
        text_id = self.create_text(key, source)
        result = self.request("POST", "/api/texts/encrypt", key, {"text_id": text_id, "key": [3, 1, 4]})
        self.assertEqual(result.status_code, 201)
        self.assertNotEqual(result.json()["content"], source)
        decrypted = self.request("POST", "/api/texts/decrypt", key, {
            "text_id": result.json()["id"], "key": [3, 1, 4],
        })
        self.assertEqual(decrypted.status_code, 201)
        self.assertEqual(decrypted.json()["content"], source)

    def test_cipher_manual_text(self):
        key = self.session()
        result = self.request("POST", "/api/texts/encrypt", key, {"text": "abc", "key": [1, 2, 3]})
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()["content"], "bdf")

    def test_invalid_cipher_payloads(self):
        key = self.session()
        for body in (
            {"text": "abc", "key": []},
            {"text": "abc", "key": [10]},
            {"text": "abc", "key": [True]},
            {"text": "abc", "text_id": 1, "key": [1]},
            {"key": [1]},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.request("POST", "/api/texts/encrypt", key, body).status_code, 422)

    def test_empty_text(self):
        key = self.session()
        self.assertEqual(self.request("POST", "/api/texts", key, {"text": ""}).status_code, 422)
        self.assertEqual(self.request("POST", "/api/texts", key, {"text": "  "}).status_code, 400)

    def test_only_original_text_can_be_edited(self):
        key = self.session()
        encrypted = self.request("POST", "/api/texts/encrypt", key, {"text": "abc", "key": [1]})
        response = self.request("PATCH", f"/api/texts/{encrypted.json()['id']}", key, {"text": "new"})
        self.assertEqual(response.status_code, 400)

    def test_user_data_isolation(self):
        first = self.session()
        text_id = self.create_text(first)
        second = self.session(SECOND)
        path = f"/api/texts/{text_id}"
        self.assertEqual(self.request("GET", "/api/texts", second).json()["texts"], [])
        self.assertEqual(self.request("GET", path, second).status_code, 404)
        self.assertEqual(self.request("PATCH", path, second, {"text": "new"}).status_code, 404)
        self.assertEqual(self.request("DELETE", path, second).status_code, 404)
        self.assertEqual(self.request("POST", "/api/texts/encrypt", second, {
            "text_id": text_id, "key": [1],
        }).status_code, 404)
        self.assertEqual(self.request("GET", path, first).status_code, 200)

    def test_history_isolated_and_clearable(self):
        first = self.session()
        self.create_text(first, "private content")
        second = self.session(SECOND)
        history = self.request("GET", "/api/history", first).json()["history"]
        self.assertTrue(any(entry["action"] == "create_text" for entry in history))
        self.assertTrue(all(entry["login"] == CREDENTIALS["login"] for entry in history))
        self.assertNotIn("private content", json.dumps(history))
        self.assertNotIn(CREDENTIALS["password"], json.dumps(history))
        self.assertEqual(self.request("DELETE", "/api/history", first).status_code, 204)
        self.assertEqual(self.request("GET", "/api/history", first).json()["total"], 0)
        self.assertGreater(self.request("GET", "/api/history", second).json()["total"], 0)

    def test_json_persistence(self):
        key = self.session()
        text_id = self.create_text(key)
        root = Path(self.directory.name)
        for filename in ("users.json", "texts.json", "history.json"):
            with (root / filename).open(encoding="utf-8") as file:
                content = json.load(file)
            self.assertIn("records", content)
            self.assertIn("next_id", content)
        with TestClient(create_app(root)) as client:
            login = client.post("/api/auth/login", json=CREDENTIALS).json()["api_key"]
            headers, _ = self.signed("GET", f"/api/texts/{text_id}", login)
            self.assertEqual(client.get(f"/api/texts/{text_id}", headers=headers).status_code, 200)

    def test_corrupted_json_returns_503(self):
        key = self.session()
        (Path(self.directory.name) / "texts.json").write_text("{broken", encoding="utf-8")
        self.assertEqual(self.request("GET", "/api/texts", key).status_code, 503)

    def test_failed_replace_preserves_old_file(self):
        storage = JsonStorage(self.directory.name)
        storage.insert("texts", {"content": "old", "type": "user_text", "user_id": 1})
        old = (Path(self.directory.name) / "texts.json").read_bytes()
        with patch("additional_functions.os.replace", side_effect=OSError("simulated write error")):
            with self.assertRaises(StorageError):
                storage.insert("texts", {"content": "new", "type": "user_text", "user_id": 1})
        self.assertEqual((Path(self.directory.name) / "texts.json").read_bytes(), old)
        self.assertFalse(list(Path(self.directory.name).glob("*.tmp")))

    def test_unique_text_ids(self):
        key = self.session()
        texts = ["Первый текст", "Второй текст", "Третий текст"]
        ids = []
        for text in texts:
            ids.append(self.create_text(key, text))
        self.assertEqual(len(set(ids)), len(texts))
        response = self.request("GET", "/api/texts", key)
        self.assertEqual(response.status_code, 200)
        saved = response.json()["texts"]
        self.assertEqual(len(saved), len(texts))
        actual = [(item["id"], item["content"]) for item in saved]
        self.assertCountEqual(actual, list(zip(ids, texts)))


if __name__ == "__main__":
    unittest.main()
