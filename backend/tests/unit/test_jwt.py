import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.auth.jwt import TokenError, verify_token

ISSUER = "https://auth.example.test"


def _token(key: Ed25519PrivateKey, **overrides: object) -> str:
    claims = {"sub": "user-1", "email": "a@b.c", "iss": ISSUER, "exp": int(time.time()) + 600}
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm="EdDSA")


def test_valid_token() -> None:
    key = Ed25519PrivateKey.generate()
    claims = verify_token(_token(key), key.public_key(), issuer=ISSUER)
    assert claims.sub == "user-1" and claims.email == "a@b.c"


def test_expired_token() -> None:
    key = Ed25519PrivateKey.generate()
    with pytest.raises(TokenError):
        verify_token(_token(key, exp=int(time.time()) - 5), key.public_key(), issuer=ISSUER)


def test_wrong_key_or_issuer() -> None:
    key, other = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    with pytest.raises(TokenError):
        verify_token(_token(key), other.public_key(), issuer=ISSUER)
    with pytest.raises(TokenError):
        verify_token(_token(key, iss="https://evil"), key.public_key(), issuer=ISSUER)


def test_hs256_is_rejected() -> None:
    key = Ed25519PrivateKey.generate()
    forged = jwt.encode(
        {"sub": "x", "iss": ISSUER, "exp": int(time.time()) + 60}, "secret", algorithm="HS256"
    )
    with pytest.raises(TokenError):
        verify_token(forged, key.public_key(), issuer=ISSUER)
