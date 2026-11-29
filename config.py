import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Safe .env loader (with fallback if python-dotenv is not installed yet)
env_path = os.path.join(BASE_DIR, ".env")
if os.path.exists(env_path):
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path)
    except ImportError:
        # Native fallback parser for .env
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


class Config:
    """ArenaX Application Configuration"""

    # Secret Key for session signing and CSRF
    SECRET_KEY = os.getenv("SECRET_KEY", "arenax_cyber_secret_key_2026_x99")

    # MariaDB / MySQL Configuration (XAMPP default: root / no password)
    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "esports_db")

    # Connection Pool Settings
    MYSQL_POOL_NAME = "arenax_pool"
    MYSQL_POOL_SIZE = int(os.getenv("MYSQL_POOL_SIZE", 10))

    # Session Cookies Configuration
    SESSION_COOKIE_NAME = "arenax_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "False").lower() in ("true", "1", "yes")
    PERMANENT_SESSION_LIFETIME = 86400 * 7  # 7 Days
    SESSION_INACTIVITY_TIMEOUT_SECONDS = int(os.getenv("SESSION_INACTIVITY_TIMEOUT_SECONDS", 1800))  # 30 Minutes

    # Uploads & Static Directories
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    PROFILE_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "profile")
    TEAM_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "teams")
    TOURNAMENT_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "tournaments")
    OCR_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "ocr")
    SUPPORT_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "support")
    TEMP_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "temp")

    EXCEL_IMPORT_DIR = os.path.join(BASE_DIR, "static", "excel", "imports")
    EXCEL_EXPORT_DIR = os.path.join(BASE_DIR, "static", "excel", "exports")
    PDF_EXPORT_DIR = os.path.join(BASE_DIR, "static", "pdf", "exports")

    # Upload Limitations
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB Max Upload
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
    ALLOWED_EXCEL_EXTENSIONS = {"xlsx", "xls", "csv"}

    # Mail Server (SMTP) Settings
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "True").lower() in ("true", "1", "yes")
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "noreply@arenax.com")

    # Twilio (Optional Swappable Provider)
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_FROM_EMAIL = os.getenv("TWILIO_FROM_EMAIL", "")

    # Google OAuth Configuration
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")

    # Logging
    LOG_DIR = os.path.join(BASE_DIR, "logs")
    APP_LOG_FILE = os.path.join(LOG_DIR, "app.log")
    ADMIN_LOG_FILE = os.path.join(LOG_DIR, "admin.log")
    ERROR_LOG_FILE = os.path.join(LOG_DIR, "error.log")

    # Application Branding
    APP_NAME = "ArenaX"
    APP_TAGLINE = "Compete. Conquer. Become Legend."

    # Supported Active Games (exactly three for new tournaments / registration)
    # Valorant remains a valid historical ENUM value in the database.
    ACTIVE_GAMES = ["Free Fire", "BGMI", "Call of Duty: Mobile"]

    # Game-wise maximum registered squad slots (not in-game lobby size)
    GAME_SLOT_LIMITS = {
        "Free Fire": 12,
        "BGMI": 20,
        "PUBG Mobile / BGMI": 20,
        "Call of Duty: Mobile": 20,
    }

    # Default starting-lineup size per game (overridable per tournament.roster_size)
    GAME_ROSTER_SIZE = {
        "Free Fire": 4,
        "BGMI": 4,
        "Call of Duty: Mobile": 4,
        "Valorant": 5,
    }

    GAME_FORMAT_NOTES = {
        "Free Fire": "Squad slots: 12 maximum. 4 players per registered squad.",
        "BGMI": "Squad slots: 20 maximum. 4 players per registered squad. 1 kill = 1 kill point.",
        "Call of Duty: Mobile": "Squad slots: 20 maximum. Roster size follows the tournament configuration.",
        "Valorant": "Historical title. New tournaments cannot be created for Valorant.",
    }

    # Game-specific Player Roles (single source of truth)
    GAME_PLAYER_ROLES = {
        "Free Fire": [
            "Primary Rusher",
            "Secondary Rusher",
            "Supporter",
            "Sniper",
        ],
        "BGMI": [
            "IGL",
            "Entry Fragger",
            "Assaulter",
            "Support",
            "Scout",
        ],
        "PUBG Mobile / BGMI": [
            "IGL",
            "Entry Fragger",
            "Assaulter",
            "Support",
            "Scout",
        ],
        "Call of Duty: Mobile": [
            "IGL",
            "Slaying / Entry",
            "Support",
            "Objective / Anchor",
        ],
        "Valorant": [
            "IGL",
            "Duelist",
            "Initiator",
            "Controller",
            "Sentinel",
        ],
    }

    # Game-specific Maps (single source of truth)
    GAME_MAPS = {
        "Free Fire": [
            "Bermuda",
            "Purgatory",
            "Kalahari",
            "Alpine",
            "NeXTerra",
            "Solara",
        ],
        "BGMI": [
            "Erangel",
            "Miramar",
            "Sanhok",
            "Vikendi",
        ],
        "PUBG Mobile / BGMI": [
            "Erangel",
            "Miramar",
            "Sanhok",
            "Vikendi",
        ],
        "Call of Duty: Mobile": [
            "Nuketown",
            "Shipment",
            "Crash",
        ],
        "Valorant": [
            "Haven",
            "Bind",
            "Split",
            "Ascent",
        ],
    }

    DEFAULT_TEAM_LOGO = "default_team.png"
    TEAM_LOGO_MAX_BYTES = 5 * 1024 * 1024
    TEAM_LOGO_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Ranking after equal total points: placement points, then kills, then team id.
    RANKING_TIE_BREAK = ("total_points", "total_rank_points", "total_kills", "team_id")
    MVP_TIE_BREAK = ("total_kills", "total_damage", "player_name")

    # Email Verification & OTP Security
    OTP_EXPIRY_MINUTES = 5
    OTP_MAX_ATTEMPTS = 5
    OTP_RESEND_COOLDOWN_SECONDS = 60

    CERTIFICATE_DIR = os.path.join(BASE_DIR, "static", "pdf", "certificates")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}