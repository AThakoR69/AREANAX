from flask import Blueprint, jsonify, request
from models import Tournament, Leaderboard, Team, User
from utils.db import query_db
from datetime import datetime

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/server-time")
def server_time():
    """Provides server time for live sync clocks and tournament countdowns."""
    now = datetime.now()
    return jsonify({
        "timestamp": now.timestamp(),
        "formatted_time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "time_str": now.strftime("%I:%M:%S %p"),
        "timezone": "IST (UTC+5:30)"
    })


@api_bp.route("/tournaments/search")
def search_tournaments():
    query = request.args.get("q", "").strip()
    game = request.args.get("game", "")
    tournaments = Tournament.get_all(game=game if game != "All" else None, search=query, limit=10)
    return jsonify({"tournaments": tournaments})


@api_bp.route("/stats")
def platform_stats():
    total_prize = query_db("SELECT COALESCE(SUM(prize_pool), 0) as total FROM tournaments", one=True)
    return jsonify({
        "total_users": User.count(),
        "total_tournaments": Tournament.count(),
        "total_teams": Team.count(),
        "total_prize_pool": float(total_prize["total"]) if total_prize else 0
    })
