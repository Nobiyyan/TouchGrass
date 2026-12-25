"""Hash dan otorisasi password pengaturan."""

import hashlib
import hmac
import secrets

from .model import SettingsError

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 256


def validate_new_password(password):
    if not isinstance(password, str):
        raise SettingsError("Password harus berupa teks.")

    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise SettingsError("Password harus 8 sampai 256 karakter.")

    if not password.strip():
        raise SettingsError("Password tidak boleh hanya berisi spasi.")

    if any(ord(c) < 32 or ord(c) == 127 for c in password):
        raise SettingsError("Password mengandung karakter kontrol.")

    try:
        password.encode("utf-8")
    except UnicodeError:
        raise SettingsError("Karakter password tidak valid.") from None


def _parse_hash(encoded):
    if not isinstance(encoded, str):
        return None

    try:
        algorithm, count, salt_hex, digest_hex = encoded.split("$")

        if algorithm != ALGORITHM or count != str(ITERATIONS):
            return None

        salt = bytes.fromhex(salt_hex)
        digest = bytes.fromhex(digest_hex)

        if len(salt) != 16 or len(digest) != 32:
            return None

        return salt, digest

    except ValueError:
        return None


def make_password_hash(password):
    validate_new_password(password)

    salt = secrets.token_bytes(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )

    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, encoded):
    parsed = _parse_hash(encoded)

    if parsed is None or not isinstance(password, str):
        return False

    if not 1 <= len(password) <= MAX_PASSWORD_LENGTH:
        return False

    try:
        data = password.encode("utf-8")
    except UnicodeError:
        return False

    salt, expected = parsed

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        data,
        salt,
        ITERATIONS
    )

    return hmac.compare_digest(digest, expected)


def get_settings_hash(raw):
    security = raw.get("security", {})

    if not isinstance(security, dict):
        raise SettingsError("Bagian security pada konfigurasi rusak.")

    encoded = security.get("settings_password_hash", "")

    if encoded != "" and _parse_hash(encoded) is None:
        raise SettingsError("Hash password pengaturan tidak valid.")

    return encoded


def authorize_password(raw, current="", new=None):
    encoded = get_settings_hash(raw)

    if encoded and not verify_password(current, encoded):
        raise SettingsError("Password pengaturan salah.")

    if new is None:
        return None

    return make_password_hash(new)