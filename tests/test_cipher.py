import unittest

from text_functions import gronsfeld_decrypt, gronsfeld_encrypt


class CipherTests(unittest.TestCase):
    def test_english(self):
        self.assertEqual(gronsfeld_encrypt("abc", [1, 2, 3]), "bdf")

    def test_russian_yo(self):
        self.assertEqual(gronsfeld_encrypt("ЕеЁё", [1]), "ЁёЖж")

    def test_wraparound(self):
        self.assertEqual(gronsfeld_encrypt("ЯяZz", [1]), "АаAa")
        self.assertEqual(gronsfeld_decrypt("АаAa", [1]), "ЯяZz")

    def test_non_letters_preserved_and_counted_in_key(self):
        self.assertEqual(gronsfeld_encrypt("A B!", [1, 2, 3]), "B E!")

    def test_mixed_alphabets_roundtrip(self):
        source = "Привет, Hello! Ёж. 123 😀"
        self.assertEqual(gronsfeld_decrypt(gronsfeld_encrypt(source, [3, 1, 4]), [3, 1, 4]), source)

    def test_zero_digit(self):
        self.assertEqual(gronsfeld_encrypt("Текст Test!", [0]), "Текст Test!")

    def test_invalid_key(self):
        for key in ([], [-1], [10], [True], ["1"], [1] * 1025):
            with self.subTest(key=str(key)[:20]):
                with self.assertRaises(ValueError):
                    gronsfeld_encrypt("a", key)
