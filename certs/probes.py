"""HTTPS 证书有效性探测。

要点：
1. 必须带超时，避免阻塞；
2. 默认校验上下文遇到「已过期 / 自签 / 链不完整」会直接握手失败，
   拿不到证书内容，因此失败后要用 CERT_NONE 再取一次证书；
3. 必须传 server_hostname（SNI），否则多域名服务器会返回错误证书。
"""
import datetime
import socket
import ssl
import time

from cryptography import x509


def _fail(target: str, message: str) -> dict:
    return {
        "target": target,
        "valid": False,
        "chain_verified": False,
        "not_before": None,
        "not_after": None,
        "days_left": None,
        "issuer": None,
        "serial_number": None,
        "error": message,
    }


def _fetch_der(host: str, port: int, timeout: float, verify: bool) -> bytes:
    if verify:
        context = ssl.create_default_context()
    else:
        # 仅用于读取证书内容，不代表证书可信
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with context.wrap_socket(sock, server_hostname=host) as tls_sock:
            return tls_sock.getpeercert(binary_form=True)


def probe_certificate(host: str, port: int = 443, timeout: float = 5.0) -> dict:
    """检测 host:port 的 HTTPS 证书当前是否有效（可访问且未过期）。"""
    target = f"{host}:{port}"
    started = time.perf_counter()
    der = None
    chain_verified = False
    verify_error = None

    try:
        der = _fetch_der(host, port, timeout, verify=True)
        chain_verified = True
    except ssl.SSLCertVerificationError as exc:
        verify_error = getattr(exc, "verify_message", None) or str(exc)
        try:
            der = _fetch_der(host, port, timeout, verify=False)
        except socket.timeout:
            return _fail(target, "timeout")
        except socket.gaierror:
            return _fail(target, "dns_resolution_failed")
        except ConnectionRefusedError:
            return _fail(target, "connection_refused")
        except (ssl.SSLError, OSError) as exc2:
            return _fail(target, f"tls_handshake_failed: {exc2}")
    except socket.timeout:
        return _fail(target, "timeout")
    except socket.gaierror:
        return _fail(target, "dns_resolution_failed")
    except ConnectionRefusedError:
        return _fail(target, "connection_refused")
    except (ssl.SSLError, OSError) as exc:
        return _fail(target, f"tls_handshake_failed: {exc}")

    if not der:
        return _fail(target, "empty_certificate")

    try:
        cert = x509.load_der_x509_certificate(der)
    except ValueError as exc:
        return _fail(target, f"certificate_parse_failed: {exc}")

    now = datetime.datetime.now(datetime.timezone.utc)
    not_after = getattr(cert, "not_valid_after_utc", None)
    not_before = getattr(cert, "not_valid_before_utc", None)
    if not_after is None:  # 兼容旧版 cryptography
        not_after = cert.not_valid_after.replace(tzinfo=datetime.timezone.utc)
        not_before = cert.not_valid_before.replace(tzinfo=datetime.timezone.utc)

    days_left = (not_after - now).days
    valid = chain_verified and days_left >= 0
    error = None
    if not chain_verified and verify_error:
        error = f"certificate_verification_failed: {verify_error}"
    elif days_left < 0:
        error = "certificate_expired"

    return {
        "target": target,
        "valid": valid,
        "chain_verified": chain_verified,
        "not_before": not_before.isoformat(),
        "not_after": not_after.isoformat(),
        "days_left": days_left,
        "issuer": cert.issuer.rfc4514_string(),
        "serial_number": format(cert.serial_number, "x"),
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
        "error": error,
    }
