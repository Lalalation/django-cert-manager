"""敏感字段加解密工具。

加密算法使用 Fernet（AES-128-CBC + HMAC-SHA256），密钥来自环境变量
FIELD_ENCRYPTION_KEY，禁止硬编码进仓库。
"""
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    key = getattr(settings, "FIELD_ENCRYPTION_KEY", "")
    if not key:
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_KEY 未配置，请参考 .env.example 生成密钥"
        )
    try:
        return Fernet(key.encode("utf-8") if isinstance(key, str) else key)
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured(f"FIELD_ENCRYPTION_KEY 格式非法：{exc}") from exc


def encrypt(plaintext: str) -> str:
    """明文 -> 密文（URL-safe base64 字符串，可直接存 TextField）。"""
    if plaintext is None:
        raise ValueError("待加密内容不能为 None")
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt(token: str) -> str:
    """密文 -> 明文；密文损坏或密钥不匹配时抛出 ValueError。"""
    if not token:
        raise ValueError("密文为空")
    try:
        return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("密文无法解密：密钥不匹配或内容已被篡改") from exc


def mask(secret: str, keep: int = 4) -> str:
    """生成脱敏展示串，接口层只允许返回这个，绝不返回明文。"""
    if not secret:
        return ""
    if len(secret) <= keep:
        return "*" * len(secret)
    return "*" * (len(secret) - keep) + secret[-keep:]
