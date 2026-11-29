"""
Scoreboard, ranking, winner, and MVP helpers.

Ranking (overall, deterministic):
  1. Total points (placement + kill points) descending
  2. Total placement/rank points descending
  3. Total kills descending
  4. Team id ascending

MVP (when individual player_match_scores exist):
  1. Total recorded kills descending
  2. Total recorded damage descending (NULL damage ignored in the tie-break,
     treated as lower than any recorded damage)
  3. Player name ascending, then player/team id for a stable winner

Winner and MVP are only surfaced when tournament results are confirmed
(results_finalized = 1 or status = Completed with results_finalized set).
"""
from utils.db import query_db
from utils.games import team_logo_url, get_roster_size, get_game_winner_term, format_game_wins
from utils.points import recalculate_tournament_leaderboard


FINALIZED_MATCH_STATUSES = ("Completed", "Result Published")


def results_are_confirmed(tournament: dict) -> bool:
    if not tournament:
        return False
    if tournament.get("results_finalized"):
        return True
    return False


def attach_logo(row: dict) -> dict:
    if not row:
        return row
    row["logo_url"] = team_logo_url(row.get("logo_image"))
    return row


def get_overall_standings(tournament_id: int) -> list:
    tourney = query_db("SELECT id, title, game FROM tournaments WHERE id = %s", (tournament_id,), one=True)
    game = tourney["game"] if tourney else "BGMI"
    winner_term = get_game_winner_term(game)

    rows = query_db(
        """
        SELECT
            l.*,
            COALESCE((
                SELECT COUNT(ms.id)
                FROM match_scores ms
                WHERE ms.tournament_id = l.tournament_id
                  AND ms.team_id = l.team_id
                  AND ms.rank = 1
            ), 0) AS wins,
            t.team_name,
            t.logo_image,
            t.leader_name,
            t.user_id
        FROM leaderboard l
        JOIN teams t ON l.team_id = t.id
        WHERE l.tournament_id = %s
        ORDER BY l.final_rank ASC, l.total_points DESC, l.total_kills DESC, l.team_id ASC
        """,
        (tournament_id,),
    ) or []
    standings = [attach_logo(dict(r)) for r in rows]
    for r in standings:
        w_count = int(r.get("wins") or 0)
        r["wins"] = w_count
        r["winner_term"] = winner_term
        r["wins_display"] = format_game_wins(game, w_count)
    return standings


def get_match_standings(tournament_id: int, match_id: int) -> list:
    tourney = query_db("SELECT id, title, game FROM tournaments WHERE id = %s", (tournament_id,), one=True)
    game = tourney["game"] if tourney else "BGMI"
    winner_term = get_game_winner_term(game)

    rows = query_db(
        """
        SELECT
            ms.id,
            ms.match_id,
            ms.tournament_id,
            ms.team_id,
            ms.rank AS match_rank,
            ms.rank AS final_rank,
            ms.rank_points,
            ms.rank_points AS total_rank_points,
            ms.kills,
            ms.kills AS total_kills,
            ms.kill_points,
            ms.kill_points AS total_kill_points,
            ms.total_points,
            1 AS matches_played,
            t.team_name,
            t.logo_image,
            t.leader_name
        FROM match_scores ms
        JOIN teams t ON ms.team_id = t.id
        WHERE ms.tournament_id = %s AND ms.match_id = %s
        ORDER BY ms.rank ASC, ms.total_points DESC, ms.kills DESC, ms.team_id ASC
        """,
        (tournament_id, match_id),
    ) or []
    standings = [attach_logo(dict(r)) for r in rows]
    for r in standings:
        is_win = (r.get("match_rank") == 1 or r.get("final_rank") == 1)
        r["is_winner"] = is_win
        r["wins"] = 1 if is_win else 0
        r["winner_term"] = winner_term
        r["wins_display"] = format_game_wins(game, 1 if is_win else 0)

    # Attach individual player kills/damage for this match
    p_rows = query_db(
        "SELECT team_id, player_name, kills, damage FROM player_match_scores WHERE match_id = %s ORDER BY id ASC",
        (match_id,)
    ) or []
    p_by_team = {}
    for p in p_rows:
        p_by_team.setdefault(p["team_id"], []).append(dict(p))
    for r in standings:
        r["players"] = p_by_team.get(r["team_id"], [])

    return standings


def get_match_points_matrix(tournament_id: int, matches: list) -> dict:
    """team_id -> {match_id: total_points for that match only}."""
    matrix = {}
    rows = query_db(
        """
        SELECT team_id, match_id, total_points
        FROM match_scores
        WHERE tournament_id = %s
        """,
        (tournament_id,),
    ) or []
    for row in rows:
        matrix.setdefault(row["team_id"], {})[row["match_id"]] = row["total_points"]
    return matrix


def get_champion(tournament: dict):
    if not results_are_confirmed(tournament):
        return None
    standings = get_overall_standings(tournament["id"])
    if not standings:
        return None
    return standings[0]


def get_mvp(tournament: dict):
    """
    Returns the MVP dict from recorded player_match_scores, or None if
    individual stats are missing or results are unconfirmed.
    """
    if not results_are_confirmed(tournament):
        return None

    tournament_id = tournament["id"]
    rows = query_db(
        """
        SELECT
            pms.player_name,
            pms.in_game_uid,
            pms.team_id,
            t.team_name,
            t.logo_image,
            COALESCE(tp.player_role, '') AS player_role,
            SUM(pms.kills) AS total_kills,
            SUM(CASE WHEN pms.damage IS NULL THEN 0 ELSE pms.damage END) AS total_damage,
            SUM(CASE WHEN pms.damage IS NULL THEN 0 ELSE 1 END) AS damage_rows,
            COUNT(pms.id) AS matches_recorded
        FROM player_match_scores pms
        JOIN teams t ON pms.team_id = t.id
        LEFT JOIN team_players tp
            ON tp.team_id = pms.team_id
           AND (
                (pms.player_id IS NOT NULL AND tp.id = pms.player_id)
                OR (pms.in_game_uid IS NOT NULL AND tp.in_game_uid = pms.in_game_uid)
                OR LOWER(tp.player_name) = LOWER(pms.player_name)
           )
        WHERE pms.tournament_id = %s
        GROUP BY pms.player_name, pms.in_game_uid, pms.team_id, t.team_name, t.logo_image, tp.player_role
        ORDER BY total_kills DESC, total_damage DESC, pms.player_name ASC, pms.team_id ASC
        """,
        (tournament_id,),
    )
    if not rows:
        return None

    mvp = dict(rows[0])
    mvp["logo_url"] = team_logo_url(mvp.get("logo_image"))
    if not mvp.get("damage_rows"):
        mvp["total_damage_display"] = None
    else:
        mvp["total_damage_display"] = mvp.get("total_damage")
    return mvp


def get_team_public_details(tournament, team, match_id: int = None):
    tournament_id = tournament["id"]
    team_id = team["id"]
    roster_size = get_roster_size(tournament.get("game"), tournament)

    players = query_db(
        "SELECT id, player_name, in_game_uid, player_role FROM team_players WHERE team_id = %s ORDER BY id ASC",
        (team_id,),
    ) or []

    overall = query_db(
        """
        SELECT * FROM leaderboard
        WHERE tournament_id = %s AND team_id = %s
        """,
        (tournament_id, team_id),
        one=True,
    )

    matches = query_db(
        "SELECT * FROM matches WHERE tournament_id = %s ORDER BY match_number ASC",
        (tournament_id,),
    ) or []

    match_scores = query_db(
        """
        SELECT ms.*, m.match_number, m.map_name, m.status AS match_status
        FROM match_scores ms
        JOIN matches m ON m.id = ms.match_id
        WHERE ms.tournament_id = %s AND ms.team_id = %s
        ORDER BY m.match_number ASC
        """,
        (tournament_id, team_id),
    ) or []

    selected_match = None
    if match_id:
        selected_match = query_db(
            """
            SELECT ms.*, m.match_number, m.map_name, m.status AS match_status
            FROM match_scores ms
            JOIN matches m ON m.id = ms.match_id
            WHERE ms.tournament_id = %s AND ms.team_id = %s AND ms.match_id = %s
            """,
            (tournament_id, team_id, match_id),
            one=True,
        )
        if not selected_match:
            m_info = query_db(
                "SELECT id AS match_id, match_number, map_name, status AS match_status FROM matches WHERE id = %s AND tournament_id = %s",
                (match_id, tournament_id),
                one=True,
            )
            if m_info:
                selected_match = dict(m_info)
        player_stats = query_db(
            """
            SELECT pms.*, m.match_number, m.map_name
            FROM player_match_scores pms
            JOIN matches m ON m.id = pms.match_id
            WHERE pms.tournament_id = %s AND pms.team_id = %s AND pms.match_id = %s
            ORDER BY pms.id ASC
            """,
            (tournament_id, team_id, match_id),
        ) or []
    else:
        player_stats = query_db(
            """
            SELECT pms.*, m.match_number, m.map_name
            FROM player_match_scores pms
            JOIN matches m ON m.id = pms.match_id
            WHERE pms.tournament_id = %s AND pms.team_id = %s
            ORDER BY m.match_number ASC, pms.id ASC
            """,
            (tournament_id, team_id),
        ) or []

    stats_by_player = {}
    for row in player_stats:
        p_id = row.get("player_id")
        p_uid = (row.get("in_game_uid") or "").strip().lower()
        p_name = (row.get("player_name") or "").strip().lower()
        
        primary_key = f"id_{p_id}" if p_id else (f"uid_{p_uid}" if p_uid else f"name_{p_name}")
        bucket = stats_by_player.setdefault(primary_key, {"kills": 0, "damage": 0, "damage_available": False, "matches": []})
        bucket["kills"] += int(row.get("kills") or 0)
        if row.get("damage") is not None:
            bucket["damage"] += int(row["damage"])
            bucket["damage_available"] = True
        bucket["matches"].append(row)
        
        # Also alias by uid and name if not already set
        if p_uid:
            stats_by_player.setdefault(f"uid_{p_uid}", bucket)
        if p_name:
            stats_by_player.setdefault(f"name_{p_name}", bucket)

    roster = []
    for player in players:
        p_id = player.get("id")
        p_uid = (player.get("in_game_uid") or "").strip().lower()
        p_name = (player.get("player_name") or "").strip().lower()

        stats = None
        if p_id and f"id_{p_id}" in stats_by_player:
            stats = stats_by_player[f"id_{p_id}"]
        elif p_uid and f"uid_{p_uid}" in stats_by_player:
            stats = stats_by_player[f"uid_{p_uid}"]
        elif p_name and f"name_{p_name}" in stats_by_player:
            stats = stats_by_player[f"name_{p_name}"]

        damage_available = stats.get("damage_available", False) if stats else False
        roster.append({
            "player_name": player["player_name"],
            "player_role": player.get("player_role") or "—",
            "kills": stats.get("kills", 0) if stats else 0,
            "damage": stats["damage"] if damage_available else None,
            "participated": bool(stats.get("matches")) if stats else False,
            "match_stats": stats.get("matches", []) if stats else [],
        })

    return {
        "roster": roster,
        "roster_size": roster_size,
        "overall": overall,
        "selected_match": selected_match,
        "matches": matches,
        "match_scores": match_scores,
        "player_stats": player_stats,
        "logo_url": team_logo_url(team.get("logo_image")),
    }


def ensure_leaderboard(tournament_id: int):
    existing = query_db(
        "SELECT id FROM leaderboard WHERE tournament_id = %s LIMIT 1",
        (tournament_id,),
        one=True,
    )
    scores = query_db(
        "SELECT id FROM match_scores WHERE tournament_id = %s LIMIT 1",
        (tournament_id,),
        one=True,
    )
    if scores and not existing:
        recalculate_tournament_leaderboard(tournament_id)
