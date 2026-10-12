from functools import wraps
from flask import session, redirect, url_for, flash, request
from utils.db import execute_db, query_db
from utils.logger import admin_logger, app_logger


def login_required(f):
    """Decorator requiring an authenticated player user session."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator requiring an authenticated administrator session."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "admin_id" not in session:
            flash("Administrator login required.", "danger")
            return redirect(url_for("admin.admin_login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def log_admin_activity(action: str, module: str, details: str = ""):
    """Logs administrative action to the database and log file."""
    admin_id = session.get("admin_id")
    ip_address = request.remote_addr if request else "127.0.0.1"
    try:
        execute_db(
            """
            INSERT INTO activity_logs (admin_id, action, module, ip_address, details)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (admin_id, action, module, ip_address, details)
        )
        admin_logger.info(f"Admin ID {admin_id} | {module} | {action} | {details}")
    except Exception as e:
        admin_logger.error(f"Failed to record activity log: {e}")


def create_user_notification(user_id: int, title: str, message: str, notif_type: str = "info"):
    """Inserts an in-app notification for a user."""
    try:
        execute_db(
            """
            INSERT INTO notifications (user_id, title, message, type, is_read)
            VALUES (%s, %s, %s, %s, 0)
            """,
            (user_id, title, message, notif_type)
        )
    except Exception as e:
        app_logger.error(f"Failed to create notification: {e}")


def get_unread_notification_count(user_id: int) -> int:
    """Gets count of unread notifications for the user."""
    res = query_db(
        "SELECT COUNT(id) as count FROM notifications WHERE user_id = %s AND is_read = 0",
        (user_id,),
        one=True
    )
    return res["count"] if res else 0
