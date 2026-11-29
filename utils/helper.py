import secrets
import hmac
from urllib.parse import urlparse, urljoin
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
        
        # Check active status
        admin_id = session.get("admin_id")
        admin = query_db("SELECT status, role FROM admins WHERE id = %s", (admin_id,), one=True)
        if not admin or admin.get("status") == "inactive":
            session.clear()
            flash("Your administrator account is inactive or disabled. Contact Super Admin.", "danger")
            return redirect(url_for("admin.admin_login"))
        session["admin_role"] = admin.get("role", "admin")
        return f(*args, **kwargs)
    return decorated_function


def superadmin_required(f):
    """Decorator strictly requiring Super Admin role."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "admin_id" not in session:
            flash("Administrator login required.", "danger")
            return redirect(url_for("admin.admin_login", next=request.url))
        
        admin_id = session.get("admin_id")
        admin = query_db("SELECT status, role FROM admins WHERE id = %s", (admin_id,), one=True)
        if not admin or admin.get("status") == "inactive":
            session.clear()
            flash("Your administrator account is inactive.", "danger")
            return redirect(url_for("admin.admin_login"))
        
        if admin.get("role") != "superadmin":
            flash("Access denied. This section requires Super Administrator privileges.", "danger")
            return redirect(url_for("admin.dashboard"))
        
        session["admin_role"] = "superadmin"
        return f(*args, **kwargs)
    return decorated_function


def tournament_admin_required(tourney_id_param="tourney_id"):
    """
    Decorator enforcing that normal Admins can only view/manage their assigned tournaments.
    Super Admins bypass with full unrestricted platform access.
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "admin_id" not in session:
                flash("Administrator login required.", "danger")
                return redirect(url_for("admin.admin_login", next=request.url))
            
            admin_role = session.get("admin_role", "admin")
            admin_id = session.get("admin_id")
            
            if admin_role == "superadmin":
                return f(*args, **kwargs)

            # Retrieve target tournament_id from route kwargs, query params, or form
            tid = kwargs.get(tourney_id_param)
            if not tid:
                tid = request.args.get(tourney_id_param) or request.form.get(tourney_id_param)
                if not tid and tourney_id_param == "tourney_id":
                    tid = request.args.get("tournament_id") or request.form.get("tournament_id")
            
            if tid:
                try:
                    from models import AdminAssignment
                    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, int(tid)):
                        flash("Access denied. You are not assigned to manage this tournament.", "danger")
                        return redirect(url_for("admin.dashboard"))
                except (ValueError, TypeError):
                    pass
            return f(*args, **kwargs)
        return decorated_function
    return decorator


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


def create_user_notification(user_id: int, title: str, message: str, notif_type: str = "info", link: str = None, dedup: bool = True):
    """Inserts an in-app notification for a user, preventing identical unread duplicates."""
    try:
        if dedup:
            existing = query_db(
                """
                SELECT id FROM notifications
                WHERE user_id = %s AND title = %s AND message = %s AND is_read = 0
                LIMIT 1
                """,
                (user_id, title, message),
                one=True,
            )
            if existing:
                return existing["id"]

        notif_id, _ = execute_db(
            """
            INSERT INTO notifications (user_id, title, message, type, link, is_read)
            VALUES (%s, %s, %s, %s, %s, 0)
            """,
            (user_id, title, message, notif_type, link)
        )
        return notif_id
    except Exception as e:
        app_logger.error(f"Failed to create notification: {e}")
        return None


def get_recent_user_notifications(user_id: int, limit: int = 6) -> list:
    """Gets recent notifications for navbar dropdown."""
    if not user_id:
        return []
    return (
        query_db(
            "SELECT id, title, message, type, link, is_read, created_at FROM notifications WHERE user_id = %s ORDER BY id DESC LIMIT %s",
            (user_id, limit),
        )
        or []
    )


def get_unread_notification_count(user_id: int) -> int:
    """Gets count of unread notifications for the user."""
    if not user_id:
        return 0
    res = query_db(
        "SELECT COUNT(id) as count FROM notifications WHERE user_id = %s AND is_read = 0",
        (user_id,),
        one=True
    )
    return res["count"] if res else 0


def strip_room_credentials(records):
    """Remove room_id and room_password from records before sending to public templates."""
    if not records:
        return records
    if isinstance(records, dict):
        records = dict(records)
        records.pop("room_id", None)
        records.pop("room_password", None)
        return records
    result = []
    for r in records:
        row = dict(r)
        row.pop("room_id", None)
        row.pop("room_password", None)
        result.append(row)
    return result


def get_csrf_token() -> str:
    """Return or generate a per-session cryptographically secure CSRF token."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["csrf_token"] = token
    return token


def validate_csrf_token(submitted_token: str) -> bool:
    """Constant-time validation of submitted CSRF token against session token."""
    session_token = session.get("csrf_token")
    if not session_token or not submitted_token:
        return False
    return hmac.compare_digest(str(session_token), str(submitted_token))


def is_safe_redirect_url(target: str) -> bool:
    """Prevent open redirects by allowing only same-origin relative URLs."""
    if not target or not isinstance(target, str):
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def check_login_rate_limit(identifier: str, ip_address: str) -> tuple[bool, int]:
    """Return (is_locked, remaining_seconds) for repeated failed login attempts."""
    key_id = (identifier or "").strip().lower()[:150]
    key_ip = (ip_address or "0.0.0.0")[:45]
    row = query_db(
        """
        SELECT attempts, locked_until,
               TIMESTAMPDIFF(SECOND, NOW(), locked_until) AS remaining_seconds
        FROM login_attempts
        WHERE identifier = %s AND ip_address = %s
        """,
        (key_id, key_ip),
        one=True,
    )
    if not row:
        return False, 0
    rem = row.get("remaining_seconds")
    if rem is not None and int(rem) > 0:
        return True, int(rem)
    return False, 0


def record_failed_login(identifier: str, ip_address: str, max_attempts: int = 5, lockout_minutes: int = 15):
    """Increment failed login counter and apply temporary lockout after max_attempts."""
    key_id = (identifier or "").strip().lower()[:150]
    key_ip = (ip_address or "0.0.0.0")[:45]
    row = query_db(
        """
        SELECT id, attempts, TIMESTAMPDIFF(MINUTE, last_attempt_at, NOW()) AS mins_ago
        FROM login_attempts
        WHERE identifier = %s AND ip_address = %s
        """,
        (key_id, key_ip),
        one=True,
    )
    if not row:
        execute_db(
            "INSERT INTO login_attempts (identifier, ip_address, attempts, locked_until) VALUES (%s, %s, 1, NULL)",
            (key_id, key_ip),
        )
        return

    mins_ago = row.get("mins_ago")
    new_attempts = 1 if (mins_ago is not None and int(mins_ago) >= lockout_minutes) else int(row["attempts"]) + 1
    if new_attempts >= max_attempts:
        execute_db(
            """
            UPDATE login_attempts
            SET attempts = %s, locked_until = DATE_ADD(NOW(), INTERVAL %s MINUTE), last_attempt_at = NOW()
            WHERE id = %s
            """,
            (new_attempts, lockout_minutes, row["id"]),
        )
    else:
        execute_db(
            "UPDATE login_attempts SET attempts = %s, locked_until = NULL, last_attempt_at = NOW() WHERE id = %s",
            (new_attempts, row["id"]),
        )


def clear_login_attempts(identifier: str, ip_address: str):
    key_id = (identifier or "").strip().lower()[:150]
    key_ip = (ip_address or "0.0.0.0")[:45]
    execute_db(
        "DELETE FROM login_attempts WHERE identifier = %s AND ip_address = %s",
        (key_id, key_ip),
    )
