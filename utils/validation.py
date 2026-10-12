import re
from werkzeug.utils import secure_filename
from config import Config


def validate_email(email: str) -> bool:
    """Validates email format."""
    if not email or not isinstance(email, str):
        return False
    pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    return bool(re.match(pattern, email.strip()))


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Ensures password meets minimum security criteria (>=8 characters)."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    return True, ""


def validate_in_game_uid(uid: str) -> bool:
    """Validates player in-game UID (typically 5 to 20 alphanumeric characters)."""
    if not uid or not isinstance(uid, str):
        return False
    pattern = r"^[a-zA-Z0-9]{4,25}$"
    return bool(re.match(pattern, uid.strip()))


def validate_phone(phone: str) -> bool:
    """Validates international or local phone numbers."""
    if not phone or not isinstance(phone, str):
        return False
    pattern = r"^\+?[0-9]{7,15}$"
    return bool(re.match(pattern, phone.strip()))


def allowed_file(filename: str, allowed_extensions: set = None) -> bool:
    """Checks if the file extension is permitted."""
    if allowed_extensions is None:
        allowed_extensions = Config.ALLOWED_IMAGE_EXTENSIONS
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in allowed_extensions
    )


def sanitize_filename_secure(filename: str, prefix: str = "") -> str:
    """Sanitizes filename and optionally adds a safe timestamp prefix."""
    import time
    clean_name = secure_filename(filename)
    if prefix:
        return f"{prefix}_{int(time.time())}_{clean_name}"
    return f"{int(time.time())}_{clean_name}"
