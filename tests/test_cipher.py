import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from cipher import decrypt, encrypt


def test_known_example():
    assert encrypt("HELLO, WORLD", 3) == "KHOOR, ZRUOG"
    assert decrypt("KHOOR, ZRUOG", 3) == "HELLO, WORLD"


@pytest.mark.parametrize("k", range(26))
def test_round_trip(k):
    msg = "THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG 123!"
    assert decrypt(encrypt(msg, k), k) == msg


def test_non_letters_unchanged():
    s = "1 2 3, ?!\n\t- ()"
    assert encrypt(s, 7) == s
    assert decrypt(s, 7) == s


def test_shift_26_is_zero():
    assert encrypt("Abc xyz", 26) == encrypt("Abc xyz", 0) == "ABC XYZ"


def test_uppercase_output_and_wraparound():
    assert encrypt("xyz", 3) == "ABC"
    assert decrypt("abc", 3) == "XYZ"


def test_negative_and_large_shifts():
    assert encrypt("A", -1) == "Z"
    assert encrypt("A", 29) == "D"
