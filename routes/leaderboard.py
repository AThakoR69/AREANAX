from flask import Blueprint, render_template, request, jsonify, send_file, flash, redirect, url_for, session
from models import Tournament, Leaderboard, Match, Team
from utils.db import query_db
from utils.pdf_export import export_leaderboard_pdf, generate_winner_certificate
from utils.standings import get_champion, get_mvp, get_match_standings, get_overall_standings, results_are_confirmed
from utils.helper import login_required
import os

leaderboard_bp = Blueprint("leaderboard", __name__)


@leaderboard_bp.route("/leaderboard")
def live_leaderboard():
    tournaments = Tournament.get_all()
    selected_id = request.args.get("tournament_id", type=int)
    view_mode = request.args.get("view", "overall")  # 'overall' or 'match'
    selected_match_id = request.args.get("match_id", type=int)

    if not selected_id and tournaments:
        selected_id = tournaments[0]["id"]

    active_tournament = Tournament.get_by_id(selected_id) if selected_id else None
    matches = Match.get_by_tournament(selected_id) if selected_id else []

    selected_match = None
    if view_mode == "match":
        if not selected_match_id and matches:
            selected_match_id = matches[0]["id"]
        if selected_match_id:
            standings = get_match_standings(selected_id, selected_match_id)
            selected_match = next((m for m in matches if m["id"] == selected_match_id), None)
        else:
            standings = []
    else:
        standings = get_overall_standings(selected_id) if selected_id else []

    champion = get_champion(active_tournament) if active_tournament else None
    mvp = get_mvp(active_tournament) if active_tournament else None

    return render_template(
        "leaderboard.html",
        tournaments=tournaments,
        active_tournament=active_tournament,
        standings=standings,
        matches=matches,
        selected_id=selected_id,
        view_mode=view_mode,
        selected_match_id=selected_match_id,
        selected_match=selected_match,
        champion=champion,
        mvp=mvp,
        results_confirmed=results_are_confirmed(active_tournament) if active_tournament else False
    )


@leaderboard_bp.route("/leaderboard/live/<int:tournament_id>")
def live_standings_json(tournament_id):
    """AJAX JSON endpoint polled every 5 seconds for live leaderboard updates."""
    from utils.standings import get_overall_standings, attach_logo
    standings = get_overall_standings(tournament_id)
    tourney = Tournament.get_by_id(tournament_id)
    matches = Match.get_by_tournament(tournament_id) or []
    game = tourney["game"] if tourney else "BGMI"
    from utils.games import get_game_winner_term
    winner_term = get_game_winner_term(game)

    return jsonify({
        "tournament_id": tournament_id,
        "tournament_title": tourney["title"] if tourney else "Tournament",
        "game": game,
        "winner_term": winner_term,
        "status": tourney["status"] if tourney else "Upcoming",
        "is_single_match": len(matches) <= 1,
        "standings": standings
    })


@leaderboard_bp.route("/leaderboard/<int:tournament_id>/export-pdf")
def export_pdf(tournament_id):
    pdf_path = export_leaderboard_pdf(tournament_id)
    if os.path.exists(pdf_path):
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=f"ArenaX_Leaderboard_Tournament_{tournament_id}.pdf",
            mimetype="application/pdf"
        )
    flash("Failed to generate leaderboard PDF.", "danger")
    return redirect(url_for("leaderboard.live_leaderboard", tournament_id=tournament_id))


@leaderboard_bp.route("/leaderboard/<int:tournament_id>/download-certificate/<int:team_id>")
def download_certificate(tournament_id, team_id):
    """Download winner certificate for a team (only for team members or administrators)."""
    user_id = session.get("user_id")
    admin_id = session.get("admin_id")

    if not user_id and not admin_id:
        flash("You must be logged in to download certificates.", "danger")
        return redirect(url_for("auth.login"))

    team = Team.get_by_id(team_id)
    if not team:
        flash("Team not found.", "danger")
        return redirect(url_for("leaderboard.live_leaderboard", tournament_id=tournament_id))

    # Verify authorization: Must be the team owner or an administrator
    if not admin_id and team.get("user_id") != user_id:
        flash("You can only download certificates for your own registered team.", "danger")
        return redirect(url_for("leaderboard.live_leaderboard", tournament_id=tournament_id))

    pdf_path = generate_winner_certificate(tournament_id, team_id)
    if pdf_path and os.path.exists(pdf_path):
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=f"ArenaX_Winner_Certificate_{tournament_id}.pdf",
            mimetype="application/pdf"
        )
    flash("Failed to generate winner certificate. Ensure tournament results are finalized.", "danger")
    return redirect(url_for("leaderboard.live_leaderboard", tournament_id=tournament_id))
