import math
import unittest

from blossom_password_checker import assess_password, estimate_character_pool_bits


class PasswordAssessmentTests(unittest.TestCase):
    def test_common_password_is_flagged(self):
        level, bits, _ = assess_password("password")

        self.assertEqual(level, "Very unsafe")
        self.assertAlmostEqual(bits, 8 * math.log2(26))

    def test_predictable_leetspeak_and_suffix_is_flagged(self):
        level, bits, _ = assess_password("P@ssw0rd2026!")

        self.assertEqual(level, "Very unsafe")
        self.assertGreater(bits, 80)

    def test_short_password_is_flagged(self):
        level, bits, guidance = assess_password("x7!")

        self.assertEqual(level, "Weak")
        self.assertIsNotNone(bits)
        self.assertIn("educational use only", guidance)
        self.assertIn("not recommended", guidance)

    def test_keyboard_sequence_is_flagged(self):
        level, _, _ = assess_password("MyPass-asdf-Long")

        self.assertEqual(level, "Weak pattern")

    def test_long_unlisted_password_is_not_claimed_to_be_safe(self):
        level, bits, message = assess_password("Winter-River-Quartz-482")

        self.assertEqual(level, "No common match")
        self.assertGreater(bits, 60)
        self.assertIn("not proof of strength", message)

    def test_empty_password_is_not_checked(self):
        level, bits, _ = assess_password("")

        self.assertEqual(level, "Not checked")
        self.assertIsNone(bits)

    def test_entropy_uses_length_times_log2_of_detected_character_pool(self):
        password = "aA1!"

        self.assertAlmostEqual(
            estimate_character_pool_bits(password),
            len(password) * math.log2(26 + 26 + 10 + len("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")),
        )


if __name__ == "__main__":
    unittest.main()
