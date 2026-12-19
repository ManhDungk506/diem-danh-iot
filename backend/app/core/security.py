import bcrypt
import hashlib
import hmac
import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional, Union, Any
from app.core.config import settings

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Xác thực mật khẩu người dùng với chuỗi băm bcrypt."""
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    """Băm mật khẩu bằng thuật toán bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def hash_device_key(raw_key: str) -> str:
    """Băm khóa xác thực thiết bị IoT bằng HMAC-SHA256 để xác thực nhanh dưới 1ms."""
    return hmac.new(
        settings.SECRET_KEY.encode('utf-8'),
        raw_key.encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()

def verify_device_key(raw_key: str, key_hash: str) -> bool:
    """So sánh constant-time khóa thiết bị IoT."""
    if not raw_key or not key_hash:
        return False
    expected = hash_device_key(raw_key)
    return hmac.compare_digest(expected, key_hash)

def create_access_token(subject: Union[str, Any], expires_delta: Optional[timedelta] = None, role: str = "lecturer") -> str:
    """Tạo JWT access token chứa subject (username/id) và role."""
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "role": role,
        "iat": datetime.now(timezone.utc)
    }
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> Optional[dict]:
    """Giải mã và kiểm tra tính hợp lệ của token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except Exception:
        return None
