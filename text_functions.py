"""Алгоритм шифра Гронсфельда; не зависит от клиента, API и хранилища."""

ALPHABETS = (
    "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ",
    "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "abcdefghijklmnopqrstuvwxyz",
)

LETTERS = {
    char: (alphabet, position)
    for alphabet in ALPHABETS
    for position, char in enumerate(alphabet)
}


def _transform(text: str, key: list[int], direction: int) -> str:
    if not key or len(key) > 1024 or any(type(digit) is not int or not 0 <= digit <= 9 for digit in key):
        raise ValueError("Ключ должен содержать от 1 до 1024 цифр от 0 до 9")
    result = []
    for index, char in enumerate(text):
        if char in LETTERS:
            alphabet, position = LETTERS[char]
            shift = direction * key[index % len(key)]
            result.append(alphabet[(position + shift) % len(alphabet)])
        else:
            # Позиции пробелов и других символов тоже учитываются при повторении ключа.
            result.append(char)
    return "".join(result)


def gronsfeld_encrypt(text: str, key: list[int]) -> str:
    return _transform(text, key, 1)


def gronsfeld_decrypt(text: str, key: list[int]) -> str:
    return _transform(text, key, -1)
