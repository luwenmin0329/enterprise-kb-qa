# -*- coding: utf-8 -*-
"""鉴权工具：JWT 签发/校验 + 密码哈希（SDD 5.2.1、SDD-SUPPLEMENT 7.2 / 9）

约定：
- 密钥放环境变量 JWT_SECRET（.env，不进代码/git）；未配置时仅本地 Demo 用开发默认值并告警。
- 密码哈希优先 passlib[bcrypt]（requirements.txt 已含）；环境不可用时回退标准库 pbkdf2_hmac。
- JWT 优先 python-jose（requirements.txt 已含）；不可用时回退纯标准库 HS256 实现，
  签名算法与 JWT 规范（RFC 7519）一致，仅用于 Demo。
TODO(联调)：A 交付 src/permissions / src/config/settings.py 后，统一从配置读取密钥并复用其鉴权逻辑。
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Any, Dict, Optional

logger = logging.getLogger("zhida.api.security")

ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 24 * 60  # 24 小时

try:  # 优先 python-jose
    from jose import jwt as _jwt
    from jose import JWTError as _JWTError
    _JOSE_OK = True
except Exception:  # pragma: no cover
    _JOSE_OK = False

try:  # 优先 bcrypt（直接使用，绕开 passlib 1.7.4 与新版 bcrypt 的不兼容）
    import bcrypt as _bcrypt
    _BCRYPT_OK = True
except Exception:  # pragma: no cover
    _BCRYPT_OK = False


def get_jwt_secret() -> str:
    """读取 JWT 密钥；未配置时返回 Demo 默认值（仅本地）"""
    secret = os.getenv("JWT_SECRET", "")
    if not secret:
        logger.warning("未配置 JWT_SECRET，使用本地 Demo 默认密钥（仅限开发环境）")
        secret = "zhida-demo-dev-secret-do-not-use-in-prod"
    return secret


# ---------- JWT ----------

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(seg: str) -> bytes:
    return base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4))


def _jwt_sign_stdlib(header: str, body: str, secret: str) -> str:
    signing_input = f"{header}.{body}".encode()
    sig = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    return _b64url_encode(sig)


def create_token(payload: Dict[str, Any], secret: Optional[str] = None,
                 expires_minutes: int = TOKEN_EXPIRE_MINUTES) -> str:
    """签发 JWT（HS256），payload 会附加 exp 过期时间"""
    secret = secret or get_jwt_secret()
    body = {**payload, "exp": int(time.time()) + expires_minutes * 60}
    header_obj = {"alg": ALGORITHM, "typ": "JWT"}
    if _JOSE_OK:
        return _jwt.encode(body, secret, algorithm=ALGORITHM)
    # 纯标准库 HS256 回退
    header = _b64url_encode(json.dumps(header_obj, separators=(",", ":")).encode())
    payload_seg = _b64url_encode(json.dumps(body, separators=(",", ":")).encode())
    return f"{header}.{payload_seg}.{_jwt_sign_stdlib(header, payload_seg, secret)}"


def decode_token(token: str, secret: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """校验并解析 JWT；失败返回 None"""
    secret = secret or get_jwt_secret()
    try:
        if _JOSE_OK:
            return _jwt.decode(token, secret, algorithms=[ALGORITHM])
        header_seg, payload_seg, sig = token.split(".")
        expected = _jwt_sign_stdlib(header_seg, payload_seg, secret)
        if not hmac.compare_digest(sig, expected):
            return None
        body = json.loads(_b64url_decode(payload_seg))
        if body.get("exp", 0) < time.time():
            return None
        return body
    except Exception:
        return None


# ---------- 密码哈希 ----------

_BCRYPT_MAX_BYTES = 72  # bcrypt 只使用前 72 字节，超长需截断（否则新版 bcrypt 抛错）


def _bcrypt_bytes(plain: str) -> bytes:
    return plain.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(plain: str) -> str:
    """生成密码哈希（优先 bcrypt，回退 pbkdf2_hmac）"""
    if _BCRYPT_OK:
        return _bcrypt.hashpw(_bcrypt_bytes(plain), _bcrypt.gensalt()).decode("utf-8")
    salt = hashlib.sha256(os.urandom(16)).hexdigest()[:32]
    digest = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), 100_000).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(plain: str, stored: str) -> bool:
    """校验密码"""
    if _BCRYPT_OK and not stored.startswith("pbkdf2$"):
        try:
            return _bcrypt.checkpw(_bcrypt_bytes(plain), stored.encode("utf-8"))
        except Exception:
            return False
    try:
        _, salt, digest = stored.split("$")
        d = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), 100_000).hex()
        return hmac.compare_digest(d, digest)
    except Exception:
        return False
