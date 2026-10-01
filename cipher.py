"""Pure Caesar-cipher functions (no GUI code here)."""

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SIZE = len(ALPHABET)


def _shift_text(text: str, shift: int) -> str:
    out = []
    for ch in text:
        up = ch.upper()
        if len(up) == 1 and "A" <= up <= "Z":
            out.append(ALPHABET[(ord(up) - 65 + shift) % SIZE])
        else:
            out.append(ch)
    return "".join(out)


def encrypt(text: str, shift: int) -> str:
    """Turn a message into a secret code: each letter moves `shift` places forward."""
    return _shift_text(text, shift)


def decrypt(text: str, shift: int) -> str:
    """Turn a secret code back into the message."""
    return _shift_text(text, -shift)
