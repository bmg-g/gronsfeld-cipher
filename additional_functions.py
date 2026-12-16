"""JSON-хранилище: users.json, texts.json, history.json.

В каждом файле хранятся записи и счётчик постоянных идентификаторов.
Операции защищены общей RLock в рамках одного процесса сервера.
"""

import json
import os
from pathlib import Path
import threading
import uuid


class StorageError(RuntimeError):
    pass


class JsonStorage:
    FILES = {"users", "texts", "history"}

    def __init__(self, directory):
        self.directory = Path(directory)
        self.lock = threading.RLock()

    def _path(self, collection):
        if collection not in self.FILES:
            raise ValueError("Неизвестный вид данных")
        return self.directory / f"{collection}.json"

    def _read(self, collection):
        path = self._path(collection)
        try:
            with path.open("r", encoding="utf-8") as file:
                state = json.load(file)
        except FileNotFoundError:
            return {"next_id": 1, "records": []}
        except (OSError, ValueError, UnicodeError) as error:
            raise StorageError(f"Ошибка чтения {path.name}") from error
        if not isinstance(state, dict) or not isinstance(state.get("records"), list):
            raise StorageError(f"Неверная структура {path.name}")
        records = state["records"]
        ids = []
        for record in records:
            if not isinstance(record, dict) or type(record.get("id")) is not int or record["id"] < 1:
                raise StorageError(f"Некорректная запись в {path.name}")
            ids.append(record["id"])
        next_id = state.get("next_id")
        if (type(next_id) is not int or next_id <= max(ids, default=0)
                or len(ids) != len(set(ids))):
            raise StorageError(f"Некорректные идентификаторы в {path.name}")
        return state

    def _write(self, collection, state):
        path = self._path(collection)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with temporary.open("x", encoding="utf-8") as file:
                json.dump(state, file, ensure_ascii=False, indent=2, allow_nan=False)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, path)
        except (OSError, ValueError, TypeError) as error:
            raise StorageError(f"Ошибка записи {path.name}") from error
        finally:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass

    def records(self, collection):
        with self.lock:
            return self._read(collection)["records"]

    def insert(self, collection, fields):
        with self.lock:
            state = self._read(collection)
            record = {**fields, "id": state["next_id"]}
            state["next_id"] += 1
            state["records"].append(record)
            self._write(collection, state)
            return record

    def replace(self, collection, record):
        with self.lock:
            state = self._read(collection)
            for index, existing in enumerate(state["records"]):
                if existing["id"] == record["id"]:
                    state["records"][index] = record
                    self._write(collection, state)
                    return
            raise StorageError("Запись для обновления не найдена")

    def remove_where(self, collection, predicate):
        with self.lock:
            state = self._read(collection)
            previous = len(state["records"])
            state["records"] = [record for record in state["records"] if not predicate(record)]
            removed = previous - len(state["records"])
            if removed:
                self._write(collection, state)
            return removed
