from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from utils.helper import login_required, get_unread_notification_count
from utils.db import query_db, execute_db
from models import User, Team

user_bp = Blueprint("user", __name__)


@user_bp.route("/dashboard")
@login_required
def dashboard():
    user_id = session.get("user_id")
    user = User.get_by_id(user_id)

    # Fetch user's registered teams / tournaments
    registered_tournaments = Team.get_user_registered_teams(user_id)

    # Fetch user notifications
    notifications = query_db(
        "SELECT * FROM notifications WHERE user_id = %s ORDER BY id DESC LIMIT 10",
        (user_id,)
    )

    # User statistics
    total_tournaments_joined = len(registered_tournaments)
    active_matches = sum(1 for t in registered_tournaments if t.get("tournament_status") == "Ongoing")

    return render_template(
        "dashboard.html",
        user=user,
        registered_tournaments=registered_tournaments,
        notifications=notifications,
        total_tournaments_joined=total_tournaments_joined,
        active_matches=active_matches,
        unread_notifs=get_unread_notification_count(user_id)
    )


@user_bp.route("/notifications")
@login_required
def notifications():
    user_id = session.get("user_id")
    notifs = query_db(
        "SELECT * FROM notifications WHERE user_id = %s ORDER BY id DESC",
        (user_id,)
    )
    # Mark all as read
    execute_db("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (user_id,))
    return render_template("notifications.html", notifications=notifs)


@user_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id):
    user_id = session.get("user_id")
    execute_db("UPDATE notifications SET is_read = 1 WHERE id = %s AND user_id = %s", (notif_id, user_id))
    return jsonify({"success": True})
