"""Assess passwords locally with common-pattern checks and bit estimates.

Short-password guidance distinguishes the educational minimum from a recommendation.
"""

import math
import re
import string
from typing import Optional

COMMON_PASSWORDS = frozenset(
    {
        "123456",
        "1234567",
        "12345678",
        "123456789",
        "1234567890",
        "123123",
        "111111",
        "000000",
        "654321",
        "121212",
        "112233",
        "123321",
        "123qwe",
        "qwerty",
        "qwerty123",
        "qwertyuiop",
        "asdfgh",
        "asdfghjkl",
        "zxcvbn",
        "1q2w3e4r",
        "1qaz2wsx",
        "abc123",
        "abcdef",
        "password",
        "password1",
        "password123",
        "passw0rd",
        "p@ssw0rd",
        "iloveyou",
        "letmein",
        "welcome",
        "welcome1",
        "admin",
        "admin123",
        "administrator",
        "login",
        "guest",
        "root",
        "changeme",
        "secret",
        "monkey",
        "dragon",
        "football",
        "baseball",
        "basketball",
        "master",
        "sunshine",
        "princess",
        "starwars",
        "trustno1",
        "whatever",
        "freedom",
        "qazwsx",
        "killer",
        "cheese",
        "computer",
        "internet",
        "michael",
        "jessica",
        "charlie",
        "shadow",
        "superman",
        "batman",
        "harley",
        "jordan",
        "ashley",
        "lovely",
        "flower",
        "mustang",
        "access",
        "hello",
        "hello123",
        "test",
        "test123",
        "abc12345",
        "iloveyou1",
        "pass1234",
        "qwerty1",
        "11111111",
        "88888888",
        "99999999",
        "00000000",
    }
)

_LEET_TRANSLATION = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "@": "a",
        "$": "s",
    }
)
_COMMON_FRAGMENTS = (
    "1234",
    "4321",
    "abcdef",
    "qwer",
    "asdf",
    "zxcv",
    "password",
    "welcome",
    "letmein",
    "iloveyou",
)


def _password_candidates(password: str) -> set[str]:
    lowered = password.casefold()
    punctuation = string.punctuation + string.whitespace
    candidates = {lowered, lowered.rstrip(punctuation)}
    without_suffix = re.sub(r"[\W_]*\d+[\W_]*$", "", lowered)
    candidates.add(without_suffix)
    candidates.add(without_suffix.rstrip(punctuation))
    candidates.update(candidate.translate(_LEET_TRANSLATION) for candidate in tuple(candidates))
    return {candidate for candidate in candidates if candidate}


def _matches_common_password(password: str) -> bool:
    candidates = _password_candidates(password)
    return bool(candidates.intersection(COMMON_PASSWORDS))


def estimate_character_pool_bits(password: str) -> float:
    """Estimate bits under a uniform-random character-pool model."""
    if not password:
        return 0.0

    pool_size = 0
    if any(character in string.ascii_lowercase for character in password):
        pool_size += len(string.ascii_lowercase)
    if any(character in string.ascii_uppercase for character in password):
        pool_size += len(string.ascii_uppercase)
    if any(character in string.digits for character in password):
        pool_size += len(string.digits)
    if any(character in string.punctuation for character in password):
        pool_size += len(string.punctuation)
    if any(character in string.whitespace for character in password):
        pool_size += len(string.whitespace)

    pool_size += len({character for character in password if not character.isascii()})
    pool_size = max(pool_size, 1)
    return len(password) * math.log2(pool_size)


def assess_password(password: str) -> tuple[str, Optional[float], str]:
    """Return a cautious risk label, model estimate, and guidance."""
    if not password or password.isspace():
        return "Not checked", None, "Enter a password to assess."

    estimated_bits = estimate_character_pool_bits(password)

    if _matches_common_password(password):
        return (
            "Very unsafe",
            estimated_bits,
            "This matches a common password or predictable variation. Do not use it.",
        )

    lowered = password.casefold()
    if len(set(password)) == 1:
        return (
            "Very unsafe",
            estimated_bits,
            "Repeating one character is easy to guess. Choose a unique password.",
        )

    if any(fragment in lowered for fragment in _COMMON_FRAGMENTS):
        return (
            "Weak pattern",
            estimated_bits,
            "This contains a common sequence. Avoid keyboard walks and sequences.",
        )

    if len(password) < 8:
        return (
            "Weak",
            estimated_bits,
            "Eight characters are allowed for educational use only, not recommended "
            "for real accounts. Choose a longer, unique password.",
        )

    if estimated_bits < 60:
        return (
            "Needs improvement",
            estimated_bits,
            "Use a longer password—ideally 16+ random characters or a unique passphrase.",
        )

    return (
        "No common match",
        estimated_bits,
        "Not found in Blossom's small local list. This is not proof of strength; "
        "avoid reuse and personal details.",
    )
