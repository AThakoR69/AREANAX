import unittest
from utils.validation import validate_email, validate_password_strength, validate_in_game_uid


class TestAuthValidation(unittest.TestCase):

    def test_email_validation(self):
        self.assertTrue(validate_email("player@arenax.com"))
        self.assertFalse(validate_email("invalid-email"))
        self.assertFalse(validate_email(""))

    def test_password_strength(self):
        valid, msg = validate_password_strength("securepass123")
        self.assertTrue(valid)

        valid_short, msg_short = validate_password_strength("123")
        self.assertFalse(valid_short)

    def test_in_game_uid(self):
        self.assertTrue(validate_in_game_uid("5129384721"))
        self.assertTrue(validate_in_game_uid("Alpha99"))
        self.assertFalse(validate_in_game_uid("a"))

    def test_otp_expiry_validation(self):
        from datetime import datetime, timedelta
        from config import Config
        expiry_minutes = getattr(Config, "OTP_EXPIRY_MINUTES", 5)
        self.assertEqual(expiry_minutes, 5)
        self.assertIsInstance(expiry_minutes, int)


if __name__ == "__main__":
    unittest.main()
