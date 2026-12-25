import unittest

from tgsettings.model import SettingsError

from tgsettings.passwords import (
    authorize_password,
    make_password_hash,
    verify_password
)


class PasswordTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.encoded = make_password_hash("ContohUji123!")

        cls.raw = {
            "security": {
                "settings_password_hash": cls.encoded
            }
        }

    def test_correct_password(self):
        self.assertTrue(
            verify_password("ContohUji123!", self.encoded)
        )

    def test_wrong_password(self):
        self.assertFalse(
            verify_password("Salah123!", self.encoded)
        )

    def test_unique_salt(self):
        self.assertNotEqual(
            make_password_hash("ContohUji123!"),
            self.encoded
        )

    def test_invalid_password(self):
        for value in (
            "",
            "123",
            "        ",
            None,
            "a" * 257,
            "abc\n123456"
        ):
            with self.assertRaises(SettingsError):
                make_password_hash(value)

    def test_first_setup(self):
        new_hash = authorize_password(
            {},
            new="ContohUji123!"
        )

        self.assertTrue(
            verify_password("ContohUji123!", new_hash)
        )

    def test_requires_current_password(self):
        with self.assertRaises(SettingsError):
            authorize_password(self.raw, "Salah123!")

        self.assertIsNone(
            authorize_password(self.raw, "ContohUji123!")
        )

    def test_change_password(self):
        new_hash = authorize_password(
            self.raw,
            "ContohUji123!",
            "PasswordBaru123!"
        )

        self.assertTrue(
            verify_password("PasswordBaru123!", new_hash)
        )

        self.assertFalse(
            verify_password("ContohUji123!", new_hash)
        )

    def test_corrupt_hash_is_refused(self):
        with self.assertRaises(SettingsError):
            authorize_password({
                "security": {
                    "settings_password_hash": "rusak"
                }
            })


if __name__ == "__main__":
    unittest.main()