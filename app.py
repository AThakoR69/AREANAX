import os
import re
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from config import config_by_name, Config
from utils.db import init_db_pool, query_db, execute_db
from utils.helper import (
    get_unread_notification_count,
    get_recent_user_notifications,
    strip_room_credentials,
    get_csrf_token,
    validate_csrf_token,
)
from models import Tournament, Team, Match, User, Admin
from utils.logger import app_logger, error_logger
from utils.oauth import init_oauth

# Import Blueprints
from routes.auth import auth_bp
from routes.user import user_bp
from routes.admin import admin_bp
from routes.tournament import tournament_bp
from routes.leaderboard import leaderboard_bp
from routes.excel import excel_bp
from routes.ocr import ocr_bp
from routes.profile import profile_bp
from routes.api import api_bp
from routes.support import support_bp


def create_app(config_name="default"):
    """Application Factory for ArenaX"""
    app = Flask(
        __name__,
        static_folder="static",
        template_folder="templates"
    )
    app.config.from_object(config_by_name.get(config_name, config_by_name["default"]))

    # Initialize connection pool & auto-migrate schema
    with app.app_context():
        init_db_pool()

    # Ensure authentic 16:9 game cover artworks are present
    try:
        from create_game_covers import generate_all
        bgmi_path = os.path.join(app.static_folder, "images", "games", "bgmi-cover.webp")
        if not os.path.exists(bgmi_path) or os.path.getsize(bgmi_path) < 20000:
            generate_all()
    except Exception as e:
        app_logger.warning(f"Game cover asset check: {e}")

    # Start automated background match credential email scheduler
    try:
        from utils.scheduler import start_scheduler
        if not app.config.get("TESTING"):
            start_scheduler()
    except Exception as e:
        app_logger.warning(f"Scheduler startup: {e}")
    
    # Initialize OAuth
    oauth, google = init_oauth(app)
    app.oauth = oauth
    app.google = google

    # Register Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(tournament_bp)
    app.register_blueprint(leaderboard_bp)
    app.register_blueprint(excel_bp)
    app.register_blueprint(ocr_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(support_bp)

    # --------------------------------------------------------------------------
    # Single Active Session & 30-Minute Inactivity Timeout (Players & Admins)
    # --------------------------------------------------------------------------
    @app.before_request
    def enforce_single_active_session():
        if request.endpoint == "static":
            return None

        is_background_poll = (
            request.endpoint in ("leaderboard.live_standings_json", "api.server_time")
            or request.path.startswith("/leaderboard/live/")
            or request.path == "/api/server-time"
            or request.headers.get("X-Background-Poll") == "1"
        )
        should_touch = not is_background_poll
        timeout_seconds = app.config.get("SESSION_INACTIVITY_TIMEOUT_SECONDS", 1800)

        is_ajax = (
            request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or request.path.startswith("/api/")
            or "application/json" in request.headers.get("Accept", "")
        )

        if "user_id" in session:
            import time
            status = User.check_and_touch_session(
                session["user_id"],
                session.get("session_token"),
                timeout_seconds=timeout_seconds,
                touch=should_touch,
                session_last_activity=session.get("last_activity"),
            )
            if status != "ok":
                session.clear()
                msg = (
                    "Your session expired due to 30 minutes of inactivity. Please log in again."
                    if status == "expired"
                    else "Your account session is no longer active. Please log in again."
                )
                if is_ajax:
                    return jsonify({"success": False, "message": msg, "session_expired": True}), 401
                flash(msg, "warning")
                return redirect(url_for("auth.login"))
            if should_touch and session.get("last_activity") is not None:
                session["last_activity"] = int(time.time())

        if "admin_id" in session:
            import time
            status = Admin.check_and_touch_session(
                session["admin_id"],
                session.get("admin_session_token"),
                timeout_seconds=timeout_seconds,
                touch=should_touch,
                session_last_activity=session.get("admin_last_activity"),
            )
            if status != "ok":
                session.clear()
                msg = (
                    "Your session expired due to 30 minutes of inactivity. Please log in again."
                    if status == "expired"
                    else "Your account session is no longer active. Please log in again."
                )
                if is_ajax:
                    return jsonify({"success": False, "message": msg, "session_expired": True}), 401
                flash(msg, "warning")
                return redirect(url_for("admin.admin_login"))
            if should_touch and session.get("admin_last_activity") is not None:
                session["admin_last_activity"] = int(time.time())

        return None

    @app.before_request
    def enforce_csrf_protection():
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None

        force_check = request.headers.get("X-Force-CSRF-Test") == "1"
        if app.config.get("TESTING") and not force_check:
            return None

        # Google OAuth callback / ID token endpoints use OAuth state / Google JWT verification
        if request.path in ("/google/callback", "/google/token"):
            return None

        submitted = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRFToken")
            or request.headers.get("X-CSRF-Token")
        )
        if not validate_csrf_token(submitted):
            is_ajax = (
                request.headers.get("X-Requested-With") == "XMLHttpRequest"
                or request.path.startswith("/api/")
                or request.is_json
                or "application/json" in request.headers.get("Accept", "")
            )
            msg = "Security verification failed (invalid or missing CSRF token). Please refresh and try again."
            if is_ajax:
                return jsonify({"success": False, "message": msg}), 403
            flash(msg, "danger")
            return redirect(request.referrer or url_for("home"))
        return None

    @app.after_request
    def apply_security_headers_and_csrf_meta(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://accounts.google.com; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com https://accounts.google.com; "
            "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:; "
            "img-src 'self' data: blob: https://*.googleusercontent.com; "
            "connect-src 'self' https://accounts.google.com https://cdn.jsdelivr.net; "
            "frame-src 'self' https://accounts.google.com;"
        )

        # Prevent browser back-button caching of authenticated HTML pages after logout
        if ("user_id" in session or "admin_id" in session) and response.content_type and "text/html" in response.content_type:
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"

        # Inject CSRF meta tag and hidden form inputs into HTML pages automatically
        if response.content_type and "text/html" in response.content_type and not response.direct_passthrough:
            try:
                body = response.get_data(as_text=True)
                token = get_csrf_token()
                changed = False
                if 'name="csrf-token"' not in body and "</head>" in body:
                    meta_tag = f'<meta name="csrf-token" content="{token}">\n</head>'
                    body = body.replace("</head>", meta_tag, 1)
                    changed = True
                if 'name="csrf_token"' not in body and re.search(r'<form\b[^>]*method=["\']post["\']', body, re.IGNORECASE):
                    body = re.sub(
                        r'(<form\b[^>]*method=["\']post["\'][^>]*>)',
                        rf'\1\n<input type="hidden" name="csrf_token" value="{token}">',
                        body,
                        flags=re.IGNORECASE,
                    )
                    changed = True
                if changed:
                    response.set_data(body)
            except Exception:
                pass
        return response

    # --------------------------------------------------------------------------
    # Global Context Processors
    # --------------------------------------------------------------------------
    @app.context_processor
    def inject_globals():
        unread_count = 0
        recent_notifications = []
        admin_pending_support_count = 0
        if "user_id" in session:
            unread_count = get_unread_notification_count(session["user_id"])
            recent_notifications = get_recent_user_notifications(session["user_id"], limit=6)
        if "admin_id" in session:
            try:
                from models import SupportTicket
                admin_pending_support_count = SupportTicket.get_stats(
                    admin_id=session.get("admin_id"),
                    admin_role=session.get("admin_role", "admin"),
                ).get("pending", 0)
            except Exception:
                admin_pending_support_count = 0
        return {
            "app_name": Config.APP_NAME,
            "app_tagline": Config.APP_TAGLINE,
            "unread_count": unread_count,
            "recent_notifications": recent_notifications,
            "admin_pending_support_count": admin_pending_support_count,
            "csrf_token": get_csrf_token,
        }

    # --------------------------------------------------------------------------
    # Main Public Routes
    # --------------------------------------------------------------------------
    @app.route("/")
    def home():
        featured_tournaments = Tournament.get_all(limit=6)
        featured_tournaments = strip_room_credentials(featured_tournaments)
        total_tournaments = Tournament.count()
        total_teams = Team.count()
        total_matches = Match.count()

        from utils.games import canonicalize_game
        counts_res = query_db("SELECT game, COUNT(id) as count FROM tournaments GROUP BY game")
        game_counts = {}
        for row in (counts_res or []):
            canon = canonicalize_game(row.get("game") or "")
            if canon:
                game_counts[canon] = game_counts.get(canon, 0) + int(row.get("count") or 0)

        from models import GameBanner
        game_banners = GameBanner.get_all_paths()

        return render_template(
            "home.html",
            featured_tournaments=featured_tournaments,
            total_tournaments=total_tournaments,
            total_teams=total_teams,
            total_matches=total_matches,
            game_counts=game_counts,
            game_banners=game_banners
        )

    @app.route("/news")
    def latest_news():
        from models import News
        user_id = session.get("user_id")
        news_items = News.get_all(only_published=True)
        for item in news_items:
            item["user_has_liked"] = News.has_user_liked(item["id"], user_id) if user_id else False
        return render_template("latest_news.html", news_list=news_items)

    @app.route("/api/news/<int:news_id>/like", methods=["POST"])
    def toggle_news_like(news_id):
        from models import News
        user_id = session.get("user_id")
        if not user_id:
            return jsonify({"success": False, "message": "Please sign in to like news posts.", "requires_login": True}), 401

        news = News.get_by_id(news_id)
        if not news or not news.get("is_published"):
            return jsonify({"success": False, "message": "Article not found or unavailable."}), 404

        result = News.toggle_like(news_id, user_id)
        return jsonify({
            "success": True,
            "liked": result["liked"],
            "likes_count": result["likes_count"]
        })

    @app.route("/faq")
    def faq_page():
        faqs = query_db("SELECT * FROM faqs ORDER BY display_order ASC, id ASC")
        return render_template("faq.html", faqs=faqs)

    @app.route("/about")
    def about_page():
        return render_template("about.html")

    @app.route("/contact", methods=["GET", "POST"])
    def contact_page():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            subject = request.form.get("subject", "").strip()
            message = request.form.get("message", "").strip()

            if name and email and message:
                execute_db(
                    "INSERT INTO contact_messages (name, email, subject, message) VALUES (%s, %s, %s, %s)",
                    (name, email, subject, message)
                )
                flash("Thank you for reaching out! Your message has been dispatched to ArenaX organizers.", "success")
                return redirect(url_for("contact_page"))
            else:
                flash("Please fill in all mandatory contact fields.", "danger")

        return render_template("contact.html")

    @app.route("/privacy")
    def privacy_page():
        return render_template("privacy.html")

    @app.route("/terms")
    def terms_page():
        return render_template("terms.html")

    # --------------------------------------------------------------------------
    # Error Handlers
    # --------------------------------------------------------------------------
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("layout/base.html"), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        error_logger.error(f"Internal server error: {e}")
        return render_template("layout/base.html"), 500

    @app.errorhandler(413)
    def request_entity_too_large(e):
        flash("Uploaded file exceeds the maximum permitted size (16MB).", "danger")
        return redirect(request.url), 413

    return app


app = create_app(os.getenv("FLASK_ENV", "development"))

if __name__ == "__main__":
    app_logger.info("Starting ArenaX Esports Portal on http://127.0.0.1:5000 ...")
    app.run(host="0.0.0.0", port=5000, debug=True)