from flask import Blueprint, render_template, request, jsonify, send_file, flash, redirect, url_for
from models import Tournament, Leaderboard, Match
from utils.db import query_db
from utils.pdf_export import export_leaderboard_pdf
import os

leaderboard_bp = Blueprint("leaderboard", __name__)


@leaderboard_bp.route("/leaderboard")
def live_leaderboard():
    tournaments = Tournament.get_all()
    selected_id = request.args.get("tournament_id", type=int)

    if not selected_id and tournaments:
        selected_id = tournaments[0]["id"]

    active_tournament = Tournament.get_by_id(selected_id) if selected_id else None
    standings = Leaderboard.get_for_tournament(selected_id) if selected_id else []
    matches = Match.get_by_tournament(selected_id) if selected_id else []

    return render_template(
        "leaderboard.html",
        tournaments=tournaments,
        active_tournament=active_tournament,
        standings=standings,
        matches=matches,
        selected_id=selected_id
    )


@leaderboard_bp.route("/leaderboard/live/<int:tournament_id>")
def live_standings_json(tournament_id):
    """AJAX JSON endpoint polled every 5 seconds for live leaderboard updates."""
    standings = Leaderboard.get_for_tournament(tournament_id)
    tourney = Tournament.get_by_id(tournament_id)

    return jsonify({
        "tournament_id": tournament_id,
        "tournament_title": tourney["title"] if tourney else "Tournament",
        "status": tourney["status"] if tourney else "Upcoming",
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
