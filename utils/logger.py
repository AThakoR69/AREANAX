import logging
import os
from config import Config

os.makedirs(Config.LOG_DIR, exist_ok=True)

# Application logger
app_logger = logging.getLogger("ArenaX_App")
app_logger.setLevel(logging.INFO)

# File handler for app logs
if not app_logger.handlers:
    app_handler = logging.FileHandler(Config.APP_LOG_FILE, encoding="utf-8")
    app_formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s in %(module)s: %(message)s"
    )
    app_handler.setFormatter(app_formatter)
    app_logger.addHandler(app_handler)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(app_formatter)
    app_logger.addHandler(console_handler)

# Admin logger
admin_logger = logging.getLogger("ArenaX_Admin")
admin_logger.setLevel(logging.INFO)
if not admin_logger.handlers:
    admin_handler = logging.FileHandler(Config.ADMIN_LOG_FILE, encoding="utf-8")
    admin_formatter = logging.Formatter(
        "[%(asctime)s] ADMIN_ACTION [%(levelname)s]: %(message)s"
    )
    admin_handler.setFormatter(admin_formatter)
    admin_logger.addHandler(admin_handler)

# Error logger
error_logger = logging.getLogger("ArenaX_Error")
error_logger.setLevel(logging.ERROR)
if not error_logger.handlers:
    err_handler = logging.FileHandler(Config.ERROR_LOG_FILE, encoding="utf-8")
    err_formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s [%(pathname)s:%(lineno)d]: %(message)s"
    )
    err_handler.setFormatter(err_formatter)
    error_logger.addHandler(err_handler)
