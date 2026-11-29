from flask import Blueprint, jsonify, request
from models import Tournament, Leaderboard, Team, User
from utils.db import query_db
from utils.standings import get_team_public_details, team_logo_url
from utils.helper import strip_room_credentials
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
    tournaments = strip_room_credentials(tournaments)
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


@api_bp.route("/team/<int:team_id>", methods=["GET"])
def get_team_details(team_id):
    """API endpoint to fetch team details for modal/drawer."""
    tournament_id = request.args.get("tournament_id", type=int)
    match_id = request.args.get("match_id", type=int)

    if not tournament_id:
        return jsonify({"success": False, "message": "Tournament ID required"}), 400

    team = Team.get_by_id(team_id)
    if not team:
        return jsonify({"success": False, "message": "Team not found"}), 404

    tournament = Tournament.get_by_id(tournament_id)
    if not tournament:
        return jsonify({"success": False, "message": "Tournament not found"}), 404

    team_details = get_team_public_details(tournament, team, match_id=match_id)

    return jsonify({
        "success": True,
        "team": {
            "id": team["id"],
            "team_name": team["team_name"],
            "leader_name": team["leader_name"],
            "logo_url": team_logo_url(team.get("logo_image"))
        },
        "game": tournament["game"],
        "tournament_title": tournament["title"],
        "match_id": match_id,
        "selected_match": team_details.get("selected_match"),
        "roster": team_details.get("roster", []),
        "overall": team_details.get("overall", {}),
        "match_scores": team_details.get("match_scores", []),
    })
