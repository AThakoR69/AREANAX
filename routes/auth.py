from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from models import User
from utils.validation import validate_email, validate_password_strength
from utils.helper import create_user_notification
from utils.logger import app_logger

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

        # Set session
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
    session.pop("user_id", None)
    session.pop("user_name", None)
    session.pop("user_email", None)
    session.pop("user_role", None)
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


@auth_bp.route("/auth/google/login")
def google_login():
    if "user_id" in session:
        return redirect(url_for("user.dashboard"))
    
    google = current_app.google
    redirect_uri = url_for('auth.google_callback', _external=True)
    return google.authorize_redirect(redirect_uri)


@auth_bp.route("/auth/google/callback")
def google_callback():
    google = current_app.google
    
    try:
        token = google.authorize_access_token()
        user_info = google.parse_id_token(token)
        
        email = user_info.get('email', '').lower()
        name = user_info.get('name', '')
        
        if not email:
            flash("Google authentication failed: Email not provided.", "danger")
            return redirect(url_for("auth.login"))
        
        user = User.get_by_email(email)
        
        if user:
            if user.get("status") == "banned":
                flash("This account has been suspended. Please contact tournament support.", "danger")
                return redirect(url_for("auth.login"))
            
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["user_role"] = user.get("role", "player")
            
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("user.dashboard"))
        else:
            user_id = User.create(
                name=name,
                email=email,
                password=None,
                in_game_uid=None,
                contact=None,
                auth_provider='google'
            )
            
            create_user_notification(
                user_id,
                "Welcome to ArenaX!",
                "Your player profile is active. Please complete your profile settings to participate in tournaments.",
                "info"
            )
            
            session["user_id"] = user_id
            session["user_name"] = name
            session["user_email"] = email
            session["user_role"] = "player"
            
            flash(f"Welcome to ArenaX, {name}! Please complete your profile settings.", "success")
            return redirect(url_for("profile.settings"))
            
    except Exception as e:
        app_logger.error(f"Google OAuth error: {e}")
        flash("Google authentication failed. Please try again or use email/password login.", "danger")
        return redirect(url_for("auth.login"))
