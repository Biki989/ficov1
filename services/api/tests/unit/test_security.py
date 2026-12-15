"""Security primitives: password hashing, JWT, session behaviour."""
import pytest

from app.core import security


def test_password_hash_roundtrip():
    h = security.hash_password("correct horse battery")
    assert h.startswith("scrypt$")
    assert security.verify_password("correct horse battery", h)
    assert not security.verify_password("wrong password", h)


def test_password_minimum_length():
    with pytest.raises(ValueError):
        security.hash_password("short")


def test_hash_is_salted():
    a = security.hash_password("same-password-1")
    b = security.hash_password("same-password-1")
    assert a != b


def test_jwt_roundtrip():
    token = security.create_access_token("user-1", "statistician", None)
    payload = security.decode_access_token(token)
    assert payload["sub"] == "user-1"
    assert payload["role"] == "statistician"


def test_jwt_tamper_rejected():
    token = security.create_access_token("user-1", "statistician", None)
    with pytest.raises(Exception):
        security.decode_access_token(token + "x")
    with pytest.raises(Exception):
        security.decode_access_token(token[:-3] + "abc")


def test_jwt_wrong_issuer_rejected():
    import jwt as pyjwt
    token = pyjwt.encode({"sub": "u", "iss": "other"}, "dev-only-secret-change-me-6f1c2b",
                         algorithm="HS256")  # noqa: S106 (test fixture secret)
    with pytest.raises(Exception):
        security.decode_access_token(token)
