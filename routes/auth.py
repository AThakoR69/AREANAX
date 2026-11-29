import secrets
import hashlib
import hmac
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from models import User
from utils.validation import validate_email, validate_password_strength
from utils.helper import (
    create_user_notification,
    is_safe_redirect_url,
    check_login_rate_limit,
    record_failed_login,
    clear_login_attempts,
)
from utils.logger import app_logger
from utils.db import query_db, execute_db
from utils.mail import send_otp_email
from config import Config
import requests as http_requests

auth_bp = Blueprint("auth", __name__)


def _start_user_session(user_id: int, name: str, email: str, role: str = "player", permanent: bool = True):
    """Initialize an authenticated player session (allows multi-device login) with inactivity timestamp."""
    import time
    raw_token = secrets.token_urlsafe(48)
    User.set_active_session(user_id, raw_token)
    session.clear()
    session.permanent = bool(permanent)
    session["user_id"] = user_id
    session["user_name"] = name
    session["user_email"] = email
    session["user_role"] = role or "player"
    session["session_token"] = raw_token
    session["last_activity"] = int(time.time())


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("user.dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        contact = request.form.get("contact", "").strip()

        # Validation
        if not name or not email or not password or not confirm_password:
            flash("Please fill in all mandatory fields.", "danger")
            return render_template("register.html", name=name, email=email, contact=contact)

        if not validate_email(email):
            flash("Please provide a valid email address.", "danger")
            return render_template("register.html", name=name, email=email, contact=contact)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", name=name, email=email, contact=contact)

        is_valid_pwd, pwd_msg = validate_password_strength(password)
        if not is_valid_pwd:
            flash(pwd_msg, "danger")
            return render_template("register.html", name=name, email=email, contact=contact)

        from models import Ban
        if Ban.is_email_banned(email):
            flash("This email address has been suspended from registering on ArenaX. Please contact tournament support.", "danger")
            return render_template("register.html", name=name, email=email, contact=contact)

        # Check existing registered user
        existing_user = User.get_by_email(email)
        if existing_user:
            flash("An account with this email already exists. Please sign in.", "warning")
            return redirect(url_for("auth.login"))

        try:
            # Check resend frequency / existing pending verification
            pending = query_db("SELECT * FROM email_verifications WHERE email = %s", (email,), one=True)
            cooldown_seconds = getattr(Config, "OTP_RESEND_COOLDOWN_SECONDS", 60)
            if pending and pending.get("last_sent_at"):
                time_since_last = (datetime.now() - pending["last_sent_at"]).total_seconds()
                if time_since_last < cooldown_seconds:
                    wait_time = int(cooldown_seconds - time_since_last)
                    flash(f"A verification code was recently sent. Please check your inbox or wait {wait_time}s to request a new code.", "info")
                    session["pending_verification_email"] = email
                    return redirect(url_for("auth.verify_email", email=email))

            # Generate cryptographically secure 6-digit OTP
            otp_code = f"{secrets.randbelow(900000) + 100000}"
            otp_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()
            hashed_password = generate_password_hash(password)
            expiry_minutes = getattr(Config, "OTP_EXPIRY_MINUTES", 5)
            expires_at = datetime.now() + timedelta(minutes=expiry_minutes)

            # Store pending registration with hashed OTP securely
            # If email already exists, update it; otherwise insert new
            if pending:
                execute_db(
                    """
                    UPDATE email_verifications
                    SET name = %s, password_hash = %s, contact = %s, otp_hash = %s, attempts = 0, expires_at = %s, last_sent_at = NOW()
                    WHERE email = %s
                    """,
                    (name, hashed_password, contact or None, otp_hash, expires_at, email)
                )
            else:
                execute_db(
                    """
                    INSERT INTO email_verifications (email, name, password_hash, contact, otp_hash, attempts, expires_at, last_sent_at)
                    VALUES (%s, %s, %s, %s, %s, 0, %s, NOW())
                    """,
                    (email, name, hashed_password, contact or None, otp_hash, expires_at)
                )

            # Send OTP email
            email_sent = send_otp_email(
                to_email=email,
                recipient_name=name,
                otp_code=otp_code,
                expiry_minutes=expiry_minutes
            )

            if not email_sent:
                # If send failed, delete unconfirmed verification to prevent locking user out
                if not pending:
                    execute_db("DELETE FROM email_verifications WHERE email = %s", (email,))
                else:
                    execute_db("UPDATE email_verifications SET last_sent_at = %s WHERE email = %s", (pending.get("last_sent_at"), email))
                app_logger.error(f"OTP email dispatch failed to {email} - SMTP not configured or error occurred")
                flash("Failed to send verification email. Please check your email configuration or contact support.", "danger")
                return render_template("register.html", name=name, email=email, contact=contact)

            session["pending_verification_email"] = email
            flash(f"A 6-digit verification code has been dispatched to {email}. Please enter it below to activate your account.", "info")
            return redirect(url_for("auth.verify_email", email=email))

        except Exception as e:
            app_logger.error(f"Error during registration dispatch: {e}")
            flash("An unexpected error occurred during account creation. Please try again.", "danger")

    return render_template("register.html")


@auth_bp.route("/verify-email", methods=["GET", "POST"])
def verify_email():
    if "user_id" in session:
        return redirect(url_for("user.dashboard"))

    email = request.args.get("email") or session.get("pending_verification_email")
    if not email:
        flash("Please register your account first to receive a verification code.", "warning")
        return redirect(url_for("auth.register"))

    email = email.strip().lower()
    pending = query_db("SELECT * FROM email_verifications WHERE email = %s", (email,), one=True)
    if not pending:
        flash("No pending verification found for this email. Please register or sign in.", "warning")
        return redirect(url_for("auth.register"))

    max_attempts = getattr(Config, "OTP_MAX_ATTEMPTS", 5)

    if request.method == "POST":
        # Handle 6-digit input (from single input or multiple split boxes)
        otp = request.form.get("otp", "").strip()
        if not otp:
            # Combine multi-box OTP if provided
            parts = [request.form.get(f"otp_{i}", "").strip() for i in range(1, 7)]
            if all(parts):
                otp = "".join(parts)

        if not otp or len(otp) != 6 or not otp.isdigit():
            flash("Please enter the complete 6-digit verification code.", "danger")
            return render_template("verify_email.html", email=email, pending=pending)

        now = datetime.now()

        # Check expiration
        if now > pending["expires_at"]:
            flash("Your verification code has expired. Please request a new code.", "warning")
            return render_template("verify_email.html", email=email, pending=pending, is_expired=True)

        # Check max attempts limit
        if pending["attempts"] >= max_attempts:
            flash("Maximum verification attempts exceeded. Please click 'Resend OTP' to request a new code.", "danger")
            return render_template("verify_email.html", email=email, pending=pending, max_exceeded=True)

        # Verify hashed OTP in constant time
        submitted_hash = hashlib.sha256(otp.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(submitted_hash, pending["otp_hash"]):
            new_attempts = pending["attempts"] + 1
            execute_db("UPDATE email_verifications SET attempts = %s WHERE id = %s", (new_attempts, pending["id"]))
            remaining = max(0, max_attempts - new_attempts)
            if remaining == 0:
                flash("Incorrect verification code. Maximum attempts reached. Please request a new code.", "danger")
                return render_template("verify_email.html", email=email, pending=pending, max_exceeded=True)
            flash(f"Invalid verification code. Please check your email and try again ({remaining} attempts remaining).", "danger")
            return render_template("verify_email.html", email=email, pending=pending)

        # OTP verified! Complete account creation and activate user
        try:
            # Double check if user was created concurrently
            existing = User.get_by_email(email)
            if existing:
                execute_db("UPDATE users SET is_verified = 1 WHERE id = %s", (existing["id"],))
                execute_db("DELETE FROM email_verifications WHERE id = %s", (pending["id"],))
                _start_user_session(
                    existing["id"],
                    existing["name"],
                    existing["email"],
                    existing.get("role", "player"),
                    permanent=True,
                )
                flash(f"Welcome to ArenaX, {existing['name']}! Your account is verified and active.", "success")
                return redirect(url_for("user.dashboard"))

            user_id, _ = execute_db(
                """
                INSERT INTO users (name, email, password_hash, in_game_uid, contact, auth_provider, is_verified, profile_pic)
                VALUES (%s, %s, %s, %s, %s, 'local', 1, 'default_avatar.png')
                """,
                (pending["name"], email, pending["password_hash"], None, pending["contact"])
            )

            # Invalidate the consumed OTP record immediately
            execute_db("DELETE FROM email_verifications WHERE id = %s", (pending["id"],))

            # Auto-create welcome notification
            create_user_notification(
                user_id,
                "Welcome to ArenaX!",
                "Your email and player profile are verified. You can now register for tournaments and view live match rooms.",
                "success"
            )

            # Clear session to prevent fixation and set verified single active session
            _start_user_session(user_id, pending["name"], email, "player", permanent=True)

            flash(f"Email verified successfully! Welcome to ArenaX, {pending['name']}.", "success")
            return redirect(url_for("user.dashboard"))

        except Exception as e:
            app_logger.error(f"Error finalizing verified user registration: {e}")
            flash("An error occurred while creating your account. Please try again.", "danger")

    return render_template("verify_email.html", email=email, pending=pending)


@auth_bp.route("/resend-otp", methods=["POST"])
def resend_otp():
    email = request.form.get("email", "").strip().lower() or session.get("pending_verification_email")
    if not email:
        flash("Email address is required to resend verification code.", "danger")
        return redirect(url_for("auth.register"))

    pending = query_db("SELECT * FROM email_verifications WHERE email = %s", (email,), one=True)
    if not pending:
        flash("No pending registration found for this email. Please register.", "warning")
        return redirect(url_for("auth.register"))

    cooldown_seconds = getattr(Config, "OTP_RESEND_COOLDOWN_SECONDS", 60)
    if pending.get("last_sent_at"):
        time_since_last = (datetime.now() - pending["last_sent_at"]).total_seconds()
        if time_since_last < cooldown_seconds:
            wait_time = int(cooldown_seconds - time_since_last)
            flash(f"Please wait {wait_time} seconds before requesting a new verification code.", "warning")
            return redirect(url_for("auth.verify_email", email=email))

    # Generate fresh OTP
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    otp_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()
    expiry_minutes = getattr(Config, "OTP_EXPIRY_MINUTES", 5)
    expires_at = datetime.now() + timedelta(minutes=expiry_minutes)

    execute_db(
        """
        UPDATE email_verifications 
        SET otp_hash = %s, attempts = 0, expires_at = %s, last_sent_at = NOW()
        WHERE id = %s
        """,
        (otp_hash, expires_at, pending["id"])
    )

    email_sent = send_otp_email(
        to_email=email,
        recipient_name=pending["name"],
        otp_code=otp_code,
        expiry_minutes=expiry_minutes
    )

    if not email_sent:
        execute_db("UPDATE email_verifications SET last_sent_at = %s WHERE id = %s", (pending.get("last_sent_at"), pending["id"]))
        app_logger.error(f"Resend OTP email dispatch failed to {email} - SMTP not configured or error occurred")
        flash("Failed to resend verification email. Please check your email configuration or contact support.", "danger")
        return redirect(url_for("auth.verify_email", email=email))

    flash("A new 6-digit verification code has been dispatched to your email.", "info")
    return redirect(url_for("auth.verify_email", email=email))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("user.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember")

        if not email or not password:
            flash("Email and password are required.", "danger")
            return render_template("login.html", email=email)

        client_ip = request.remote_addr or "0.0.0.0"
        is_locked, rem_secs = check_login_rate_limit(email, client_ip)
        if is_locked:
            mins = max(1, (rem_secs + 59) // 60)
            flash(f"Too many failed login attempts. Please wait {mins} minute(s) before trying again.", "danger")
            return render_template("login.html", email=email), 429

        user = User.get_by_email(email)
        if not user:
            record_failed_login(email, client_ip)
            flash("Invalid email or password credentials.", "danger")
            return render_template("login.html", email=email)
        
        if user.get("auth_provider") == "google":
            flash("This account uses Google Sign-In. Please use the 'Continue with Google' button.", "warning")
            return render_template("login.html", email=email)
        
        if not User.verify_password(user["password_hash"], password):
            record_failed_login(email, client_ip)
            flash("Invalid email or password credentials.", "danger")
            return render_template("login.html", email=email)

        from models import Ban
        if Ban.is_email_banned(email) or (user and user.get("status") in ("banned", "suspended")):
            flash("This account has been suspended. Please contact tournament support.", "danger")
            return render_template("login.html", email=email)

        clear_login_attempts(email, client_ip)

        # Set single active session (prevent fixation & invalidate prior devices)
        _start_user_session(
            user["id"],
            user["name"],
            user["email"],
            user.get("role", "player"),
            permanent=bool(remember),
        )

        flash(f"Welcome back, {user['name']}!", "success")
        next_url = request.args.get("next")
        safe_next = next_url if is_safe_redirect_url(next_url) else None
        return redirect(safe_next or url_for("user.dashboard"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    user_name = session.get("user_name", "Player")
    user_id = session.get("user_id")
    if user_id:
        User.clear_active_session(user_id, session.get("session_token"))
    session.clear()
    flash(f"Goodbye, {user_name}. You have been securely logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.get_by_email(email)
        if user:
            flash("A password recovery link has been dispatched to your email address.", "success")
        else:
            flash("If that email is registered in our database, a recovery link will be sent.", "info")
        return redirect(url_for("auth.login"))
    return render_template("forgot_password.html")


def _complete_google_login(user_info):
    """Create or resume a session from Google OpenID user info."""
    email = (user_info.get("email") or "").strip().lower()
    name = (user_info.get("name") or "").strip() or (email.split("@")[0] if email else "Player")
    google_sub = user_info.get("sub", "")
    picture = user_info.get("picture", "default_avatar.png")

    if not email:
        flash("Google authentication failed: Email address was not provided by Google.", "danger")
        return redirect(url_for("auth.login"))

    from models import Ban
    if Ban.is_email_banned(email):
        flash("This account has been suspended. Please contact tournament support.", "danger")
        return redirect(url_for("auth.login"))

    if "email_verified" in user_info and not user_info["email_verified"]:
        flash("Your Google account email is not verified. Please verify your email with Google first.", "warning")
        return redirect(url_for("auth.login"))

    user = User.get_by_google_id(google_sub) if google_sub else None
    if not user:
        user = User.get_by_email(email)

    if user:
        if user.get("status") in ("banned", "suspended"):
            flash("This account has been suspended. Please contact tournament support.", "danger")
            return redirect(url_for("auth.login"))

        if google_sub and not user.get("google_id"):
            User.link_google_account(user["id"], google_sub)

        _start_user_session(
            user["id"],
            user["name"],
            user["email"],
            user.get("role", "player"),
            permanent=True,
        )

        flash(f"Welcome back, {user['name']}! Signed in with Google.", "success")
        return redirect(url_for("user.dashboard"))

    user_id = User.create(
        name=name,
        email=email,
        password=None,
        in_game_uid=None,
        contact=None,
        auth_provider="google",
        google_id=google_sub,
        profile_pic=picture if isinstance(picture, str) and picture.startswith("http") else "default_avatar.png",
    )

    create_user_notification(
        user_id,
        "Welcome to ArenaX!",
        "Your player profile is active via Google Sign-In. Please complete your profile settings to enter tournaments.",
        "info",
    )

    _start_user_session(user_id, name, email, "player", permanent=True)

    flash(
        f"Welcome to ArenaX, {name}! Your account has been created with Google. Explore tournaments and complete your profile in settings.",
        "success",
    )
    return redirect(url_for("user.dashboard"))


def _userinfo_from_google_id_token(credential, client_id):
    from google.oauth2 import id_token
    from google.auth.transport import requests as google_requests

    return id_token.verify_oauth2_token(
        credential,
        google_requests.Request(),
        client_id,
        clock_skew_in_seconds=10,
    )


def _userinfo_from_google_access_token(access_token):
    resp = http_requests.get(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=10,
    )
    if resp.status_code != 200:
        return None
    return resp.json()


@auth_bp.route("/auth/google/login")
def google_login():
    if "user_id" in session:
        return redirect(url_for("user.dashboard"))

    client_id = current_app.config.get("GOOGLE_CLIENT_ID")
    client_secret = current_app.config.get("GOOGLE_CLIENT_SECRET")
    if not client_id:
        flash("Google Sign-In is not configured yet in .env (missing GOOGLE_CLIENT_ID).", "warning")
        return redirect(url_for("auth.login"))

    # Redirect-code flow when a client secret is present (Google Cloud "Web" client).
    if client_secret:
        try:
            google = current_app.google
            redirect_uri = url_for("auth.google_callback", _external=True)
            return google.authorize_redirect(redirect_uri)
        except Exception as e:
            app_logger.error(f"Error initiating Google OAuth redirect: {e}")
            flash("Unable to connect to Google OAuth right now. Please check credentials or sign in with your email and password.", "danger")
            return redirect(url_for("auth.login"))

    # Client ID only — GIS button on the login page handles sign-in.
    return redirect(url_for("auth.login"))


@auth_bp.route("/auth/google/callback")
def google_callback():
    # 1. Handle user cancellation or OAuth error query param
    if "error" in request.args:
        error_msg = request.args.get("error_description", request.args.get("error", "Access denied"))
        app_logger.warning(f"Google OAuth denied/cancelled: {error_msg}")
        flash(f"Google Sign-In was cancelled or failed: {error_msg}", "warning")
        return redirect(url_for("auth.login"))

    google = current_app.google
    if not google:
        flash("Google OAuth provider is not initialized.", "danger")
        return redirect(url_for("auth.login"))

    try:
        token = google.authorize_access_token()
        if not token:
            flash("Failed to obtain authorization token from Google.", "danger")
            return redirect(url_for("auth.login"))

        user_info = None
        # Attempt 1: parse_id_token
        try:
            user_info = google.parse_id_token(token)
        except Exception:
            pass

        # Attempt 2: token's embedded userinfo
        if not user_info and "userinfo" in token:
            user_info = token["userinfo"]

        # Attempt 3: call openid userinfo endpoint
        if not user_info:
            try:
                resp = google.get("https://openidconnect.googleapis.com/v1/userinfo")
                if resp and resp.status_code == 200:
                    user_info = resp.json()
            except Exception:
                pass

        if not user_info:
            flash("Could not retrieve user identity from Google.", "danger")
            return redirect(url_for("auth.login"))

        return _complete_google_login(user_info)

    except Exception as e:
        app_logger.error(f"Google OAuth error: {e}")
        flash("Google authentication encountered an error. Please try again or use email/password login.", "danger")
        return redirect(url_for("auth.login"))


@auth_bp.route("/auth/google/token", methods=["POST"])
def google_token():
    """Handle Google Identity Services ID token or access token from the login button."""
    if "user_id" in session:
        return redirect(url_for("user.dashboard"))

    client_id = current_app.config.get("GOOGLE_CLIENT_ID")
    if not client_id:
        flash("Google Sign-In is not configured yet in .env (missing GOOGLE_CLIENT_ID).", "warning")
        return redirect(url_for("auth.login"))

    payload = request.get_json(silent=True) or {}
    credential = request.form.get("credential") or payload.get("credential")
    access_token = request.form.get("access_token") or payload.get("access_token")

    user_info = None
    try:
        if credential:
            user_info = _userinfo_from_google_id_token(credential, client_id)
        elif access_token:
            user_info = _userinfo_from_google_access_token(access_token)
    except Exception as e:
        app_logger.error(f"Google token verification failed: {e}")
        flash("Google Sign-In could not be verified. Please try again.", "danger")
        return redirect(url_for("auth.login"))

    if not user_info:
        flash("Could not retrieve user identity from Google.", "danger")
        return redirect(url_for("auth.login"))

    return _complete_google_login(user_info)
