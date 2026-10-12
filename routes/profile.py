import os
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models import User, Team
from utils.helper import login_required
from utils.validation import allowed_file, sanitize_filename_secure, validate_password_strength
from config import Config
from utils.logger import app_logger

profile_bp = Blueprint("profile", __name__)


@profile_bp.route("/profile")
@login_required
def view_profile():
    user_id = session.get("user_id")
    user = User.get_by_id(user_id)
    teams = Team.get_user_registered_teams(user_id)

    return render_template(
        "profile.html",
        user=user,
        teams=teams
    )


@profile_bp.route("/profile/settings", methods=["GET", "POST"])
@login_required
def profile_settings():
    user_id = session.get("user_id")
    user = User.get_by_id(user_id)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        bio = request.form.get("bio", "").strip()
        in_game_uid = request.form.get("in_game_uid", "").strip()

        profile_pic_filename = None
        if "profile_pic" in request.files:
            file = request.files["profile_pic"]
            if file and allowed_file(file.filename):
                os.makedirs(Config.PROFILE_UPLOAD_DIR, exist_ok=True)
                profile_pic_filename = sanitize_filename_secure(file.filename, prefix="avatar")
                file.save(os.path.join(Config.PROFILE_UPLOAD_DIR, profile_pic_filename))

        User.update_profile(
            user_id=user_id,
            name=name or user["name"],
            contact=contact or user["contact"],
            bio=bio,
            profile_pic=profile_pic_filename,
            in_game_uid=in_game_uid or user.get("in_game_uid")
        )

        session["user_name"] = name or user["name"]
        flash("Profile settings updated successfully.", "success")
        return redirect(url_for("profile.view_profile"))

    return render_template("profile_settings.html", user=user)


@profile_bp.route("/profile/change-password", methods=["POST"])
@login_required
def change_password():
    user_id = session.get("user_id")
    user = User.get_by_id(user_id)

    if user.get("auth_provider") == "google":
        flash("Google-authenticated accounts cannot change passwords through this form.", "warning")
        return redirect(url_for("profile.profile_settings"))

    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_new_password = request.form.get("confirm_new_password", "")

    if not User.verify_password(user["password_hash"], current_password):
        flash("Current password is incorrect.", "danger")
        return redirect(url_for("profile.profile_settings"))

    if new_password != confirm_new_password:
        flash("New passwords do not match.", "danger")
        return redirect(url_for("profile.profile_settings"))

    is_valid, msg = validate_password_strength(new_password)
    if not is_valid:
        flash(msg, "danger")
        return redirect(url_for("profile.profile_settings"))

    User.update_password(user_id, new_password)
    flash("Password updated successfully.", "success")
    return redirect(url_for("profile.view_profile"))
