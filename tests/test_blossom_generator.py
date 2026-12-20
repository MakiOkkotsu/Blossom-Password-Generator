import unittest

from blossom_generator import generate_password


class PasswordTierTests(unittest.TestCase):
    def test_strength_tier_names_match_entropy_ranges(self):
        cases = (
            (8, "Bud"),
            (10, "Floret"),
            (13, "Fluffy Blossom"),
            (16, "Full Bloom!🌸"),
        )

        for length, expected_tier in cases:
            with self.subTest(length=length):
                _, _, tier = generate_password(length=length)
                self.assertEqual(tier, expected_tier)


if __name__ == "__main__":
    unittest.main()
