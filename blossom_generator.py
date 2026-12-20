"""Create secure random passwords and estimate their strength."""

import math
import secrets
import string

SYMBOLS = "!@#$%^&*()-_=+[]{}?"


def generate_password(
    length: int = 20,
    use_upper: bool = True,
    use_lower: bool = True,
    use_digits: bool = True,
    use_symbols: bool = True,
) -> tuple[str, float, str]:
    """Return a password, its estimated entropy in bits, and a strength label."""
    pools = []
    if use_upper:
        pools.append(string.ascii_uppercase)
    if use_lower:
        pools.append(string.ascii_lowercase)
    if use_digits:
        pools.append(string.digits)
    if use_symbols:
        pools.append(SYMBOLS)

    if not pools:
        pools.append(string.ascii_lowercase)

    length = max(8, min(128, int(length)))
    all_chars = "".join(pools)

    # Add one character from each chosen group, then fill the remaining spots.
    chars = [secrets.choice(pool) for pool in pools]
    chars += [secrets.choice(all_chars) for _ in range(length - len(chars))]
    # Shuffle so the required character groups do not appear in a fixed order.
    secrets.SystemRandom().shuffle(chars)

    password = "".join(chars)
    # Entropy estimates the number of possible passwords in bits.
    entropy = length * math.log2(len(all_chars))

    if entropy < 60:
        tier = "Soft"
    elif entropy < 80:
        tier = "Strong"
    elif entropy < 100:
        tier = "Very Strong"
    else:
        tier = "Ultra Blossom 🌸"

    return password, entropy, tier