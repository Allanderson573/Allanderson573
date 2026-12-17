import os


def env_int(name: str, default: int, minimum: int = 0, maximum: int = 2_147_483_647) -> int:
    """Parse an integer setting without letting a typo prevent bot startup."""
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    if value < minimum or value > maximum:
        return default
    return value
