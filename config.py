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
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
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
    SESSION_COOKIE_SECURE = False  # Set to True in HTTPS production
    PERMANENT_SESSION_LIFETIME = 86400 * 7  # 7 Days

    # Uploads & Static Directories
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    PROFILE_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "profile")
    TEAM_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "teams")
    TOURNAMENT_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "tournaments")
    OCR_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "ocr")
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