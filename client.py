"""Консольное приложение «Шифр Гронсфельда» на основе ООП."""

from getpass import getpass
import os

from error_functions import ApiError
from password_verification import get_password
from type_of_requests import ApiClient


class GronsfeldApp:
    TEXT_TYPES = {
        "1": ("user_text", "Исходные тексты"),
        "2": ("encrypted_text", "Зашифрованные тексты"),
        "3": ("decrypted_text", "Расшифрованные тексты"),
    }
    HISTORY_ACTIONS = {
        "registration": "Регистрация",
        "login": "Вход",
        "logout": "Выход из аккаунта",
        "change_password": "Смена пароля",
        "create_text": "Добавление текста",
        "list_texts": "Просмотр списка текстов",
        "get_text": "Просмотр текста",
        "change_text": "Изменение текста",
        "delete_text": "Удаление текста",
        "encrypt": "Шифрование",
        "decrypt": "Дешифрование",
    }

    def __init__(self, api=None):
        self.api = api if api is not None else ApiClient()
        self.running = True

    @staticmethod
    def input_text(prompt):
        text = input(prompt)
        if not text.strip():
            raise ValueError("Текст не может быть пустым")
        if len(text) > 100_000:
            raise ValueError("Текст не должен превышать 100 000 символов")
        return text

    @staticmethod
    def input_key():
        values = input("Введите цифры ключа через пробел (например, 3 1 4): ").split()
        if not 1 <= len(values) <= 1024 or any(
            len(value) != 1 or not value.isascii() or not value.isdigit() for value in values
        ):
            raise ValueError("Ключ должен содержать от 1 до 1024 цифр от 0 до 9")
        return [int(value) for value in values]

    @staticmethod
    def yes(prompt):
        return input(prompt + " (да/нет): ").strip().casefold() in {"да", "д"}

    @staticmethod
    def show_text(record):
        print(f"ID {record['id']}: {record['content']}")

    def register(self):
        login = input("Введите логин: ").strip()
        result = self.api.register(login, get_password())
        print(result["message"] + ". Теперь выполните вход.")

    def login(self):
        result = self.api.login(input("Введите логин: ").strip(), getpass("Введите пароль: "))
        print(result["message"])

    def logout(self):
        self.api.logout()
        print("Вы вышли из учётной записи. API-ключ аннулирован.")

    def change_password(self):
        old_password = getpass("Введите старый пароль: ")
        result = self.api.change_password(old_password, get_password())
        print(result["message"])

    def create_text(self):
        record = self.api.create_text(self.input_text("Введите новый текст: "))
        print("Текст добавлен.")
        self.show_text(record)

    def choose_kind(self):
        for number, (_, label) in self.TEXT_TYPES.items():
            print(f"{number}. {label}")
        print("0. Назад")
        command = input("Выберите категорию: ").strip()
        if command == "0":
            return None
        if command not in self.TEXT_TYPES:
            raise ValueError("Неизвестная категория")
        return self.TEXT_TYPES[command][0]

    def show_list(self, kind):
        records = self.api.list_texts(kind)
        if not records:
            print("В этой категории нет текстов.")
        for record in records:
            self.show_text(record)
        return records

    def list_texts(self):
        kind = self.choose_kind()
        if kind:
            self.show_list(kind)

    def choose_text(self, kind):
        records = self.show_list(kind)
        if not records:
            return None
        text_id = int(input("Введите ID текста (0 — назад): "))
        if text_id == 0:
            return None
        if not any(record["id"] == text_id for record in records):
            raise ValueError("Текст с таким ID не найден в списке")
        return text_id

    def view_text(self):
        kind = self.choose_kind()
        if kind:
            text_id = self.choose_text(kind)
            if text_id is not None:
                self.show_text(self.api.get_text(text_id))

    def change_text(self):
        text_id = self.choose_text("user_text")
        if text_id is not None:
            updated = self.api.change_text(text_id, self.input_text("Введите новый текст: "))
            print("Текст успешно изменён.")
            self.show_text(updated)

    def delete_text(self):
        kind = self.choose_kind()
        if kind:
            text_id = self.choose_text(kind)
            if text_id is not None and self.yes("Удалить текст?"):
                self.api.delete_text(text_id)
                print("Текст успешно удалён.")

    def process_cipher(self, action):
        options = {"1": "user_text"}
        print("1. Выбрать исходный текст")
        if action == "decrypt":
            print("2. Выбрать зашифрованный текст")
            options["2"] = "encrypted_text"
        print("3. Ввести текст вручную\n0. Назад")
        choice = input("Выберите источник: ").strip()
        if choice == "0":
            return
        if choice == "3":
            source = {"text": self.input_text("Введите текст: ")}
        elif choice in options:
            text_id = self.choose_text(options[choice])
            if text_id is None:
                return
            source = {"text_id": text_id}
        else:
            raise ValueError("Неизвестная команда")
        result = self.api.cipher(action, self.input_key(), **source)
        print("Зашифрованный текст:" if action == "encrypt" else "Расшифрованный текст:")
        self.show_text(result)

    def encrypt(self):
        self.process_cipher("encrypt")

    def decrypt(self):
        self.process_cipher("decrypt")

    def show_history(self):
        records = self.api.get_history()
        if not records:
            print("История запросов пуста.")
        for record in reversed(records):
            action = self.HISTORY_ACTIONS.get(record["action"], record["action"])
            details = ", ".join(f"{key}={value}" for key, value in record["details"].items()
                                if value is not None)
            print(f"{record['id']}. {record['created_at']} | {action}"
                  + (f" | {details}" if details else ""))

    def clear_history(self):
        if self.yes("Очистить историю запросов?"):
            self.api.clear_history()
            print("История очищена.")

    def stop(self):
        self.running = False

    def run(self):
        public_actions = {
            "1": ("Вход", self.login),
            "2": ("Регистрация", self.register),
            "0": ("Завершить программу", self.stop),
        }
        private_actions = {
            "1": ("Шифрование текста", self.encrypt),
            "2": ("Дешифрование текста", self.decrypt),
            "3": ("Добавить текст", self.create_text),
            "4": ("Просмотреть все тексты", self.list_texts),
            "5": ("Просмотреть один текст", self.view_text),
            "6": ("Изменить текст", self.change_text),
            "7": ("Удалить текст", self.delete_text),
            "8": ("Сменить пароль", self.change_password),
            "9": ("История запросов", self.show_history),
            "10": ("Очистить историю", self.clear_history),
            "0": ("Выйти из аккаунта", self.logout),
        }
        try:
            while self.running:
                try:
                    print("\n=== Шифр Гронсфельда ===")
                    if self.api.authenticated:
                        print("Пользователь:", self.api.login_name)
                    actions = private_actions if self.api.authenticated else public_actions
                    for number, (label, _) in actions.items():
                        print(f"{number}. {label}")
                    choice = input("Выберите действие: ").strip()
                    if choice not in actions:
                        print("Неизвестная команда.")
                        continue
                    actions[choice][1]()
                except (ApiError, ValueError) as error:
                    print("Ошибка:", error)
        except (KeyboardInterrupt, EOFError):
            print("\nПрограмма завершена.")
        finally:
            if self.api.authenticated:
                try:
                    self.api.logout()
                    print("API-ключ аннулирован.")
                except ApiError as error:
                    if error.status_code != 401:
                        print("Не удалось подтвердить завершение сеанса на сервере:", error)
                finally:
                    self.api.clear_session()


if __name__ == "__main__":
    GronsfeldApp(ApiClient(os.environ.get("GRONSFELD_SERVER_URL", "http://127.0.0.1:8000"))).run()
