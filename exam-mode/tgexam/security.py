"""Format hash usulan untuk kode pengawas dan kode darurat.

Tidak ada kode default. Hash harus disepakati dengan Settings sebelum integrasi.
"""
import hashlib
import hmac
import secrets

from .storage import ExamError

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
MIN_CODE_LENGTH = 6
MAX_CODE_LENGTH = 256


def _parse(encoded: str):
    if not isinstance(encoded, str):
        return None
    try:
        algorithm, count, salt_hex, digest_hex = encoded.split("$")
        salt, digest = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
        if algorithm != ALGORITHM or int(count) != ITERATIONS:
            return None
        if len(salt) != 16 or len(digest) != 32:
            return None
        return salt, digest
    except (ValueError, TypeError):
        return None


def valid_hash(encoded: str) -> bool:
    return _parse(encoded) is not None


def make_hash(code: str) -> str:
    if not isinstance(code, str) or not MIN_CODE_LENGTH <= len(code) <= MAX_CODE_LENGTH:
        raise ExamError(f"Kode harus {MIN_CODE_LENGTH}–{MAX_CODE_LENGTH} karakter.")
    if not code.strip():
        raise ExamError("Kode tidak boleh hanya berisi spasi.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, ITERATIONS)
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify(code: str, encoded: str) -> bool:
    parsed = _parse(encoded)
    if parsed is None or not isinstance(code, str) or not 1 <= len(code) <= MAX_CODE_LENGTH:
        return False
    salt, expected = parsed
    digest = hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, ITERATIONS)
    return hmac.compare_digest(digest, expected)
