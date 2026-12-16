"""Общая проверка сложности пароля и его скрытый ввод в клиенте."""

from getpass import getpass


def complex_password(password: str) -> bool:
    return (
        10 <= len(password) <= 128
        and any(char.isalpha() for char in password)
        and any(char.isdigit() for char in password)
        and any(char in "!@#$%^&*()_-+=<>?/:;.,~" for char in password)
    )


def get_password() -> str:
    print("Пароль: 10–128 символов, буквы, цифры и спецсимволы (например, !).")
    while True:
        password = getpass("Введите пароль: ")
        confirmation = getpass("Подтвердите пароль: ")
        if password != confirmation:
            print("Пароли не совпадают.")
        elif not complex_password(password):
            print("Пароль не соответствует требованиям.")
        else:
            return password
