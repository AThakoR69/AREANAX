from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from models import User
from utils.validation import validate_email, validate_password_strength
from utils.helper import create_user_notification
from utils.logger import app_logger
import requests as http_requests

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("user.dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        in_game_uid = request.form.get("in_game_uid", "").strip()
        contact = request.form.get("contact", "").strip()

        # Validation
        if not name or not email or not password or not confirm_password:
            flash("Please fill in all mandatory fields.", "danger")
            return render_template("register.html", name=name, email=email, in_game_uid=in_game_uid, contact=contact)

        if not validate_email(email):
            flash("Please provide a valid email address.", "danger")
            return render_template("register.html", name=name, email=email, in_game_uid=in_game_uid, contact=contact)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", name=name, email=email, in_game_uid=in_game_uid, contact=contact)

        is_valid_pwd, pwd_msg = validate_password_strength(password)
        if not is_valid_pwd:
            flash(pwd_msg, "danger")
            return render_template("register.html", name=name, email=email, in_game_uid=in_game_uid, contact=contact)

        # Check existing email
        existing_user = User.get_by_email(email)
        if existing_user:
            flash("An account with this email already exists. Please sign in.", "warning")
            return redirect(url_for("auth.login"))

        try:
            user_id = User.create(
                name=name,
                email=email,
                password=password,
                in_game_uid=in_game_uid or None,
                contact=contact or None,
                auth_provider='local'
            )

            # Auto-create welcome notification
            create_user_notification(
                user_id,
                "Welcome to ArenaX!",
                "Your player profile is active. You can now register for tournaments and view live match rooms.",
                "info"
            )

            session.clear()
            session.permanent = True
            session["user_id"] = user_id
            session["user_name"] = name
            session["user_email"] = email
            session["user_role"] = "player"

            flash(f"Welcome to ArenaX, {name}! Your registration was successful.", "success")
            return redirect(url_for("user.dashboard"))
        except Exception as e:
            app_logger.error(f"Error during registration: {e}")
            flash("An unexpected error occurred during account creation. Please try again.", "danger")

    return render_template("register.html")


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

        user = User.get_by_email(email)
        if not user:
            flash("Invalid email or password credentials.", "danger")
            return render_template("login.html", email=email)
        
        if user.get("auth_provider") == "google":
            flash("This account uses Google Sign-In. Please use the 'Continue with Google' button.", "warning")
            return render_template("login.html", email=email)
        
        if not User.verify_password(user["password_hash"], password):
            flash("Invalid email or password credentials.", "danger")
            return render_template("login.html", email=email)

        if user.get("status") == "banned":
            flash("This account has been suspended. Please contact tournament support.", "danger")
            return render_template("login.html")

        # Set session (prevent fixation by clearing before assigning)
        session.clear()
        session.permanent = bool(remember)
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        session["user_role"] = user.get("role", "player")

        flash(f"Welcome back, {user['name']}!", "success")
        next_url = request.args.get("next")
        return redirect(next_url or url_for("user.dashboard"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    user_name = session.get("user_name", "Player")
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

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        session["user_role"] = user.get("role", "player")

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

    session.clear()
    session.permanent = True
    session["user_id"] = user_id
    session["user_name"] = name
    session["user_email"] = email
    session["user_role"] = "player"

    flash(
        f"Welcome to ArenaX, {name}! Your account has been created with Google. Please set your in-game UID in profile settings.",
        "success",
    )
    return redirect(url_for("profile.profile_settings"))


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
