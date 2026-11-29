from utils.db import query_db, execute_db, get_db_cursor
from utils.logger import app_logger, error_logger

# Standard BGMI Esports Point Distribution
RANK_POINTS_TABLE = {
    1: 15,
    2: 12,
    3: 10,
    4: 8,
    5: 6,
    6: 4,
    7: 2,
    8: 1
}


def calculate_rank_points(rank: int) -> int:
    """Returns the rank points corresponding to the finishing position."""
    try:
        rank = int(rank)
        return RANK_POINTS_TABLE.get(rank, 0)
    except (ValueError, TypeError):
        return 0


def calculate_kill_points(kills: int, points_per_kill: int = 1) -> int:
    """Returns kill points (default 1 point per kill)."""
    try:
        kills = int(kills)
        return max(0, kills * points_per_kill)
    except (ValueError, TypeError):
        return 0


def calculate_match_points(rank: int, kills: int, points_per_kill: int = 1) -> dict:
    """Calculates both rank points, kill points, and total points."""
    r_pts = calculate_rank_points(rank)
    k_pts = calculate_kill_points(kills, points_per_kill)
    return {
        "rank": rank,
        "rank_points": r_pts,
        "kills": kills,
        "kill_points": k_pts,
        "total_points": r_pts + k_pts
    }


def recalculate_tournament_leaderboard(tournament_id: int):
    """
    Recalculates the full aggregated standings table for a tournament
    based on all submitted match_scores.
    """
    try:
        with get_db_cursor(commit=True, dictionary=True) as (cursor, conn):
            # 1. Clear existing leaderboard for this tournament
            cursor.execute(
                "DELETE FROM `leaderboard` WHERE `tournament_id` = %s",
                (tournament_id,)
            )

            # 2. Re-aggregate scores per team
            agg_query = """
                SELECT 
                    ms.team_id,
                    COUNT(ms.id) AS matches_played,
                    COALESCE(SUM(CASE WHEN ms.rank = 1 THEN 1 ELSE 0 END), 0) AS wins,
                    COALESCE(SUM(ms.kills), 0) AS total_kills,
                    COALESCE(SUM(ms.kill_points), 0) AS total_kill_points,
                    COALESCE(SUM(ms.rank_points), 0) AS total_rank_points,
                    COALESCE(SUM(ms.total_points), 0) AS total_points
                FROM match_scores ms
                WHERE ms.tournament_id = %s
                GROUP BY ms.team_id
                ORDER BY total_points DESC, total_rank_points DESC, total_kills DESC, team_id ASC
            """
            cursor.execute(agg_query, (tournament_id,))
            standings = cursor.fetchall()

            # Check if wins column exists in leaderboard
            cursor.execute("SHOW COLUMNS FROM `leaderboard` LIKE 'wins'")
            has_wins = cursor.fetchone() is not None

            if has_wins:
                insert_query = """
                    INSERT INTO `leaderboard` 
                    (`tournament_id`, `team_id`, `matches_played`, `wins`, `total_kills`, `total_kill_points`, `total_rank_points`, `total_points`, `final_rank`)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                for rank_num, row in enumerate(standings, start=1):
                    cursor.execute(
                        insert_query,
                        (
                            tournament_id,
                            row["team_id"],
                            row["matches_played"],
                            row["wins"],
                            row["total_kills"],
                            row["total_kill_points"],
                            row["total_rank_points"],
                            row["total_points"],
                            rank_num
                        )
                    )
            else:
                insert_query = """
                    INSERT INTO `leaderboard` 
                    (`tournament_id`, `team_id`, `matches_played`, `total_kills`, `total_kill_points`, `total_rank_points`, `total_points`, `final_rank`)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """
                for rank_num, row in enumerate(standings, start=1):
                    cursor.execute(
                        insert_query,
                        (
                            tournament_id,
                            row["team_id"],
                            row["matches_played"],
                            row["total_kills"],
                            row["total_kill_points"],
                            row["total_rank_points"],
                            row["total_points"],
                            rank_num
                        )
                    )

        app_logger.info(f"Leaderboard recalculated successfully for Tournament ID: {tournament_id}")
        return True
    except Exception as e:
        error_logger.error(f"Failed to recalculate leaderboard for Tournament ID {tournament_id}: {e}")
        return False
