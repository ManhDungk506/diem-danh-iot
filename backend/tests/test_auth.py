import pytest
from app.core.security import verify_password, get_password_hash, create_access_token, decode_access_token

def test_password_hashing():
    pwd = "secret_password"
    hashed = get_password_hash(pwd)
    assert hashed != pwd
    assert verify_password(pwd, hashed) is True
    assert verify_password("wrong_password", hashed) is False

def test_jwt_token():
    username = "test_user"
    token = create_access_token(subject=username, role="admin")
    assert isinstance(token, str)
    
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == username
    assert payload["role"] == "admin"

def test_invalid_jwt_token():
    payload = decode_access_token("invalid.token.string")
    assert payload is None
