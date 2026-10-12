import pandas as pd
from utils.db import query_db, execute_db, get_db_cursor
from utils.points import calculate_match_points, recalculate_tournament_leaderboard
from utils.logger import app_logger, error_logger


def import_match_scores_from_excel(file_path: str, tournament_id: int, match_id: int) -> dict:
    """
    Parses an uploaded Excel (.xlsx/.xls/.csv) file with Team Name, Rank, and Kills.
    Calculates points and updates match_scores and leaderboard.
    """
    results = {
        "success": False,
        "inserted_count": 0,
        "updated_count": 0,
        "errors": [],
        "warnings": []
    }

    try:
        # Read file with Pandas
        if file_path.endswith(".csv"):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)

        # Standardize column headers
        df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]

        # Identify required columns
        team_col = None
        for candidate in ["team_name", "team", "squad", "team_title"]:
            if candidate in df.columns:
                team_col = candidate
                break

        rank_col = None
        for candidate in ["rank", "position", "pos", "standing"]:
            if candidate in df.columns:
                rank_col = candidate
                break

        kills_col = None
        for candidate in ["kills", "kill", "kill_count", "frags"]:
            if candidate in df.columns:
                kills_col = candidate
                break

        if not team_col or not rank_col or not kills_col:
            results["errors"].append(
                f"Missing required columns. Expected: Team Name, Rank, Kills. Found: {list(df.columns)}"
            )
            return results

        # Fetch registered teams for this tournament
        registered_teams = query_db(
            "SELECT id, team_name FROM teams WHERE tournament_id = %s",
            (tournament_id,)
        )
        team_map = {t["team_name"].strip().lower(): t["id"] for t in registered_teams}

        with get_db_cursor(commit=True, dictionary=True) as (cursor, conn):
            for index, row in df.iterrows():
                raw_team_name = str(row[team_col]).strip() if pd.notna(row[team_col]) else ""
                if not raw_team_name or raw_team_name.lower() in ("nan", "none", ""):
                    continue

                try:
                    rank_val = int(row[rank_col])
                    kills_val = int(row[kills_col])
                except (ValueError, TypeError):
                    results["warnings"].append(f"Row {index + 2}: Invalid rank or kills value for '{raw_team_name}'. Skipped.")
                    continue

                # Find matching team ID
                team_id = team_map.get(raw_team_name.lower())

                # If team is not registered, optionally create it or record warning
                if not team_id:
                    results["warnings"].append(
                        f"Team '{raw_team_name}' is not registered in Tournament #{tournament_id}. Skipped."
                    )
                    continue

                # Calculate Points
                calc = calculate_match_points(rank_val, kills_val)

                # Check if score already exists for this team in this match
                cursor.execute(
                    "SELECT id FROM match_scores WHERE match_id = %s AND team_id = %s",
                    (match_id, team_id)
                )
                existing = cursor.fetchone()

                if existing:
                    cursor.execute(
                        """
                        UPDATE match_scores
                        SET rank = %s, rank_points = %s, kills = %s, kill_points = %s, total_points = %s
                        WHERE id = %s
                        """,
                        (calc["rank"], calc["rank_points"], calc["kills"], calc["kill_points"], calc["total_points"], existing["id"])
                    )
                    results["updated_count"] += 1
                else:
                    cursor.execute(
                        """
                        INSERT INTO match_scores 
                        (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (match_id, tournament_id, team_id, calc["rank"], calc["rank_points"], calc["kills"], calc["kill_points"], calc["total_points"])
                    )
                    results["inserted_count"] += 1

        # Recalculate full tournament leaderboard
        recalculate_tournament_leaderboard(tournament_id)

        results["success"] = True
        app_logger.info(
            f"Excel match scores imported for Match {match_id}: {results['inserted_count']} added, {results['updated_count']} updated."
        )

    except Exception as e:
        error_logger.error(f"Error importing match scores from Excel: {e}")
        results["errors"].append(str(e))

    return results
