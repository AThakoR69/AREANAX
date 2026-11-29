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


def validate_image_upload(file_storage, allowed_extensions: set = None, max_size_bytes: int = 5 * 1024 * 1024) -> tuple[bool, str]:
    """
    Validates file extension, size limit, and verifies real image content using Pillow.
    Ensures safe, uncorrupted, and non-malicious image uploads.
    """
    if allowed_extensions is None:
        allowed_extensions = {"png", "jpg", "jpeg", "webp"}

    if not file_storage or not file_storage.filename:
        return False, "No file selected."

    filename = file_storage.filename
    if "." not in filename:
        return False, "File lacks a valid extension."

    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in allowed_extensions:
        return False, f"Invalid format '{ext}'. Allowed formats: {', '.join(sorted(allowed_extensions)).upper()}."

    # Validate file size
    try:
        file_storage.seek(0, 2)  # Seek to end
        file_size = file_storage.tell()
        file_storage.seek(0)  # Reset to beginning

        if file_size > max_size_bytes:
            max_mb = max_size_bytes // (1024 * 1024)
            return False, f"File size exceeds maximum limit of {max_mb}MB."
        if file_size == 0:
            return False, "Uploaded file is empty."
    except Exception as e:
        return False, f"Unable to verify file size: {e}"

    # Verify actual image content with Pillow
    try:
        from PIL import Image
        img = Image.open(file_storage.stream)
        img.verify()  # Verifies file integrity and headers
        file_storage.stream.seek(0)  # Crucial: seek back to 0 so caller can read/save it

        # Verify format matches expected image formats
        fmt = (img.format or "").upper()
        allowed_pillow_formats = {"PNG", "JPEG", "WEBP", "MPO"}
        if fmt not in allowed_pillow_formats:
            return False, f"Invalid image header format ({fmt})."
    except Exception as e:
        return False, f"Corrupted or invalid image file: {e}"

    return True, ""


def validate_game(game_name: str) -> bool:
    """Validates that a game is one of the 3 active supported games."""
    if not game_name or not isinstance(game_name, str):
        return False
    from config import Config
    active = [g.lower() for g in getattr(Config, "ACTIVE_GAMES", ["Free Fire", "BGMI", "Call of Duty: Mobile"])]
    # Also accept PUBG Mobile / BGMI as alias of BGMI
    if game_name.lower() in ("pubg mobile / bgmi", "pubg mobile", "bgmi"):
        return True
    return game_name.lower() in active


def validate_player_role(game_name: str, role: str) -> bool:
    """Validates that a player role is valid for the given game."""
    if not role or not isinstance(role, str):
        return False
    from config import Config
    roles_map = getattr(Config, "GAME_PLAYER_ROLES", {})
    # Match game
    for g_key, r_list in roles_map.items():
        if g_key.lower() == game_name.lower() or (game_name.lower() in ("bgmi", "pubg mobile / bgmi") and g_key.lower() in ("bgmi", "pubg mobile / bgmi")):
            return role.strip().lower() in [r.lower() for r in r_list]
    # Fallback default roles if not specifically mapped
    return True


def validate_game_map(game_name: str, map_name: str) -> bool:
    """Validates that a map is permitted for the specified game."""
    from utils.games import validate_game_map as _v_map
    return _v_map(game_name, map_name)


def process_and_save_tournament_banner(
    file_storage=None,
    base64_data: str = None,
    output_dir: str = None,
    target_width: int = 1280,
    target_height: int = 720
) -> tuple[bool, str, str]:
    """
    Processes and crops tournament banner to fixed 16:9 ratio.
    Accepts uploaded file_storage or base64 data URL from client-side cropper.
    Returns: (success: bool, filename: str, error_msg: str)
    """
    import os
    import time
    import uuid
    import base64
    import io
    from PIL import Image
    from config import Config

    if output_dir is None:
        output_dir = getattr(Config, "TOURNAMENT_UPLOAD_DIR", "static/uploads/tournaments")
    os.makedirs(output_dir, exist_ok=True)

    img = None
    try:
        # Case 1: Base64 data from client crop
        if base64_data and isinstance(base64_data, str) and "base64," in base64_data:
            header, encoded = base64_data.split("base64,", 1)
            raw_bytes = base64.b64decode(encoded)
            img = Image.open(io.BytesIO(raw_bytes))
        # Case 2: File storage upload
        elif file_storage and hasattr(file_storage, "filename") and file_storage.filename:
            ok, err = validate_image_upload(file_storage, allowed_extensions={"png", "jpg", "jpeg", "webp"}, max_size_bytes=10 * 1024 * 1024)
            if not ok:
                return False, "", err
            file_storage.stream.seek(0)
            img = Image.open(file_storage.stream)
        else:
            return False, "", "No banner file or crop data provided."

        if img is None:
            return False, "", "Failed to read image content."

        # Convert palette/RGBA modes to RGB for clean JPEG output
        if img.mode in ("RGBA", "P", "LA"):
            background = Image.new("RGB", img.size, (17, 24, 39))  # Dark esports canvas fallback
            if img.mode == "P":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")

        # Fixed 16:9 Aspect Ratio Calculation & Center Crop
        target_ratio = 16.0 / 9.0
        orig_w, orig_h = img.size
        orig_ratio = orig_w / float(orig_h)

        if abs(orig_ratio - target_ratio) > 0.02:
            if orig_ratio > target_ratio:
                # Image is too wide -> crop horizontal edges
                new_w = int(orig_h * target_ratio)
                left = (orig_w - new_w) // 2
                img = img.crop((left, 0, left + new_w, orig_h))
            else:
                # Image is too tall -> crop vertical edges
                new_h = int(orig_w / target_ratio)
                top = (orig_h - new_h) // 2
                img = img.crop((0, top, orig_w, top + new_h))

        # Standardize resize to target dimension (e.g. 1280x720) with high-quality resampling
        img = img.resize((target_width, target_height), Image.Resampling.LANCZOS)

        # Generate unique, safe filename
        filename = f"tourney_banner_{int(time.time())}_{uuid.uuid4().hex[:8]}.jpg"
        dest_path = os.path.join(output_dir, filename)

        # Save with high quality and optimization
        img.save(dest_path, "JPEG", quality=88, optimize=True)
        return True, filename, ""

    except Exception as e:
        return False, "", f"Banner image processing failed: {e}"

