import re
import pandas as pd
from utils.db import query_db, get_db_cursor
from utils.points import calculate_match_points, recalculate_tournament_leaderboard
from utils.logger import app_logger, error_logger

PLAYER_SLOTS = (1, 2, 3, 4)


def clean_team_name_key(name: str) -> str:
    """
    Normalizes team name for robust matching:
    - Lowercase & strip
    - Collapse extra whitespace
    - Strip leading/trailing non-alphanumeric (brackets, punctuation, clan tags like [AX], #, etc.)
    - Removes internal punctuation for fuzzy matching
    """
    if not name:
        return ""
    text = str(name).strip().lower()
    # Replace common OCR misreads / symbols
    text = re.sub(r"[\t\r\n]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_alphanumeric_only(name: str) -> str:
    """Strips all punctuation and spaces for deeply normalized matching."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def find_best_team_match(candidate_name: str, registered_teams: list) -> tuple:
    """
    Matches an OCR or Excel extracted team name against registered tournament teams using:
    1. Exact match (case-insensitive & stripped)
    2. Normalized whitespace & punctuation match
    3. Alphanumeric strip match (e.g. 'GodLike-Esports' vs 'GodLike Esports')
    4. Controlled fuzzy matching with difflib (cutoff 0.75)
    Returns: (matched_team_id, matched_team_name, match_type, candidate_list)
    """
    import difflib

    if not candidate_name or not registered_teams:
        return None, None, "unmatched", []

    raw_clean = candidate_name.strip()
    key_clean = clean_team_name_key(raw_clean)
    alpha_clean = clean_alphanumeric_only(raw_clean)

    # 1. Exact case-insensitive match
    for team in registered_teams:
        t_name = team["team_name"].strip()
        if t_name.lower() == raw_clean.lower():
            return team["id"], t_name, "exact", []

    # 2. Whitespace & punctuation cleaned match
    for team in registered_teams:
        t_name = team["team_name"].strip()
        if clean_team_name_key(t_name) == key_clean:
            return team["id"], t_name, "normalized", []

    # 3. Alphanumeric strip match
    if alpha_clean:
        for team in registered_teams:
            t_name = team["team_name"].strip()
            if clean_alphanumeric_only(t_name) == alpha_clean:
                return team["id"], t_name, "alphanumeric", []

    # 4. Controlled fuzzy matching
    names_map = {team["team_name"].strip(): team for team in registered_teams}
    all_names = list(names_map.keys())
    
    close_matches = difflib.get_close_matches(raw_clean, all_names, n=3, cutoff=0.72)
    if not close_matches and key_clean:
        close_matches = difflib.get_close_matches(key_clean, all_names, n=3, cutoff=0.70)

    if close_matches:
        top_name = close_matches[0]
        # Calculate similarity ratio
        ratio = difflib.SequenceMatcher(None, key_clean, clean_team_name_key(top_name)).ratio()
        if ratio >= 0.85:
            # High-confidence fuzzy match
            best_team = names_map[top_name]
            return best_team["id"], top_name, "fuzzy_high", close_matches
        else:
            # Candidate match needs admin verification
            best_team = names_map[top_name]
            return best_team["id"], top_name, "candidate", close_matches

    return None, None, "unmatched", []


def normalize_header(name) -> str:
    """Trim, lowercase, and treat the Book4 typo 'danage' as damage."""
    text = str(name or "").strip().lower()
    text = text.replace("danage", "damage")
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    return text


def _blank(value) -> bool:
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except TypeError:
        pass
    text = str(value).strip()
    return text == "" or text.lower() in ("nan", "none", "null", "—", "-", "n/a")


def parse_rank(value):
    if _blank(value):
        return None, "Rank is required."
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    text = text.lstrip("#").strip()
    if not re.fullmatch(r"\d+", text):
        return None, f"Rank '{value}' is not a valid position."
    rank = int(text)
    if rank < 1:
        return None, "Rank must be 1 or higher."
    return rank, None


def parse_optional_int(value, label):
    """None means the cell was left blank. Negative numbers are rejected."""
    if _blank(value):
        return None, None
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    if not re.fullmatch(r"-?\d+", text):
        return None, f"{label} must be a whole number."
    number = int(text)
    if number < 0:
        return None, f"{label} cannot be negative."
    return number, None


def _column_map(columns):
    normalized = {normalize_header(col): col for col in columns}
    keys = set(normalized)

    def pick(candidates):
        for name in candidates:
            if name in keys:
                return normalized[name]
        return None

    team_col = pick(["team_name", "team", "squad", "team_title"])
    rank_col = pick(["rank", "position", "pos", "standing"])
    kills_col = pick(["team_kills", "kills", "kill", "kill_count", "frags"])

    player_names = {}
    player_kills = {}
    player_damage = {}
    for key, original in normalized.items():
        # Match player name column e.g. player_1, p1, player1, player_1_name, p1_name
        m_name = re.fullmatch(r"(?:player|p)_?(\d+)(?:_name)?", key)
        if m_name:
            slot = int(m_name.group(1))
            if slot in PLAYER_SLOTS:
                player_names[slot] = original
                continue
        # Match player kills or damage e.g. player_1_kills, player_1_damage
        m_stat = re.fullmatch(r"(?:player|p)_?(\d+)_(kills|kill|damage|dmg)", key)
        if m_stat:
            slot = int(m_stat.group(1))
            kind = m_stat.group(2)
            if slot in PLAYER_SLOTS:
                if kind in ("kills", "kill"):
                    player_kills[slot] = original
                else:
                    player_damage[slot] = original

    return team_col, rank_col, kills_col, player_names, player_kills, player_damage


def _row_has_result(row, team_col, kills_col, player_names, player_kills, player_damage) -> bool:
    if team_col and not _blank(row.get(team_col)):
        return True
    if kills_col and not _blank(row.get(kills_col)):
        return True
    for col in list(player_names.values()) + list(player_kills.values()) + list(player_damage.values()):
        if not _blank(row.get(col)):
            return True
    return False


def read_score_frame(file_path: str) -> pd.DataFrame:
    if file_path.lower().endswith(".csv"):
        return pd.read_csv(file_path)
    try:
        xl = pd.ExcelFile(file_path)
        target_sheet = 0
        for sheet in xl.sheet_names:
            norm = sheet.strip().lower()
            if "score" in norm or "match" in norm or "result" in norm or "standing" in norm:
                target_sheet = sheet
                break
        return pd.read_excel(file_path, sheet_name=target_sheet)
    except Exception:
        return pd.read_excel(file_path)


def parse_score_rows(file_path: str, tournament_id: int = None, match_id: int = None) -> dict:
    """
    Read and validate a workbook without writing to the database.
    Blank rank-example rows are ignored. Invalid rows are returned, not dropped.
    Automatically validates and sorts rows in ascending order by Rank (1, 2, 3...).
    """
    report = {
        "rows": [],
        "errors": [],
        "warnings": [],
        "columns_ok": False,
    }

    try:
        frame = read_score_frame(file_path)
    except Exception as exc:
        report["errors"].append(f"The spreadsheet could not be read: {exc}")
        return report

    if frame is None or frame.empty:
        report["errors"].append("The spreadsheet has no data rows.")
        return report

    team_col, rank_col, kills_col, player_names, player_kills, player_damage = _column_map(frame.columns)
    if not team_col or not rank_col or not kills_col:
        report["errors"].append(
            "Missing required columns. Expected Rank, Team Name, and Team Kills. "
            f"Found: {', '.join(str(c) for c in frame.columns)}"
        )
        return report
    report["columns_ok"] = True

    if tournament_id and match_id:
        match = query_db(
            "SELECT id, tournament_id FROM matches WHERE id = %s",
            (match_id,),
            one=True,
        )
        if not match or int(match["tournament_id"]) != int(tournament_id):
            report["errors"].append("The selected match does not belong to the selected tournament.")

    # Pre-fetch registered teams for validation if tournament_id is provided
    registered_teams = []
    if tournament_id:
        registered_teams = query_db(
            "SELECT id, team_name FROM teams WHERE tournament_id = %s",
            (tournament_id,)
        ) or []

    seen_teams = {}
    seen_ranks = {}

    for index, source in frame.iterrows():
        if not _row_has_result(source, team_col, kills_col, player_names, player_kills, player_damage):
            continue

        row_number = int(index) + 2
        errors = []
        warnings = []
        team_name = "" if _blank(source.get(team_col)) else str(source.get(team_col)).strip()
        if not team_name:
            errors.append("Team name is required.")

        rank, rank_error = parse_rank(source.get(rank_col))
        if rank_error:
            errors.append(rank_error)
        elif rank is not None:
            if rank in seen_ranks:
                errors.append(f"Duplicate rank #{rank}. Already assigned on row {seen_ranks[rank]}.")
            else:
                seen_ranks[rank] = row_number

        team_kills, kills_error = parse_optional_int(source.get(kills_col), "Team kills")
        if kills_error:
            errors.append(kills_error)
        elif team_kills is None:
            errors.append("Team kills are required.")

        # Find team roster if possible
        matched_team_id, canonical_name, match_type, _ = find_best_team_match(team_name, registered_teams) if registered_teams else (None, None, "unmatched", [])
        roster = []
        if matched_team_id:
            roster = query_db(
                "SELECT id, player_name, in_game_uid FROM team_players WHERE team_id = %s ORDER BY id ASC",
                (matched_team_id,)
            ) or []

        players = []
        recorded_kills = []
        for slot in PLAYER_SLOTS:
            # Player Name (new Update 6.0 column format)
            name_raw = source.get(player_names.get(slot)) if slot in player_names else None
            p_name = str(name_raw).strip() if not _blank(name_raw) else None

            # Player Kills (supported for backward compatibility)
            kill_value, kill_error = parse_optional_int(
                source.get(player_kills.get(slot)) if slot in player_kills else None,
                f"Player {slot} kills",
            )
            # Player Damage
            damage_value, damage_error = parse_optional_int(
                source.get(player_damage.get(slot)) if slot in player_damage else None,
                f"Player {slot} damage",
            )
            if kill_error:
                errors.append(kill_error)
            if damage_error:
                errors.append(damage_error)
            if slot in player_kills and kill_value is not None:
                recorded_kills.append(kill_value)

            # Validate player name against roster if roster is known and player name was supplied
            if p_name and roster:
                roster_match = next((p for p in roster if p["player_name"].lower() == p_name.lower()), None)
                if not roster_match:
                    warnings.append(
                        f"Player '{p_name}' in slot {slot} is not in the registered roster for team '{canonical_name or team_name}'."
                    )

            players.append({
                "slot": slot,
                "name": p_name or (roster[slot - 1]["player_name"] if slot <= len(roster) else None),
                "kills": kill_value,
                "damage": damage_value
            })

        if team_kills is not None and len(recorded_kills) == 4 and sum(recorded_kills) != team_kills:
            warnings.append(
                f"Team kills ({team_kills}) do not equal the sum of player kills ({sum(recorded_kills)}). "
                "Both values will be saved as entered."
            )

        team_key = team_name.lower()
        if team_name and team_key in seen_teams:
            errors.append(f"Duplicate team row. '{team_name}' was already listed on row {seen_teams[team_key]}.")
        elif team_name:
            seen_teams[team_key] = row_number

        report["rows"].append({
            "row_number": row_number,
            "team_name": team_name,
            "rank": rank,
            "team_kills": team_kills,
            "players": players,
            "errors": errors,
            "warnings": warnings,
        })
        report["warnings"].extend([f"Row {row_number}: {item}" for item in warnings])

    if not report["rows"] and not report["errors"]:
        report["errors"].append("No team results were found. Fill in team name, rank, and team kills.")

    # Sort rows by Rank ascending (1, 2, 3...)
    # Rows with missing or invalid ranks are placed at the bottom with their errors
    report["rows"].sort(
        key=lambda r: (
            0 if r.get("rank") is not None else 1,
            r.get("rank") if r.get("rank") is not None else 999999,
            r.get("row_number", 0)
        )
    )

    report["errors"].extend(
        f"Row {row['row_number']}: {item}"
        for row in report["rows"]
        for item in row["errors"]
    )
    return report


def rows_from_form(form) -> list:
    """Rebuild preview rows from the editable confirmation form."""
    ranks = form.getlist("rank[]")
    teams = form.getlist("team_name[]")
    kills = form.getlist("team_kills[]")
    slots = {
        slot: {
            "name": form.getlist(f"p{slot}_name[]"),
            "kills": form.getlist(f"p{slot}_kills[]"),
            "damage": form.getlist(f"p{slot}_damage[]"),
        }
        for slot in PLAYER_SLOTS
    }
    rows = []
    seen = {}
    seen_ranks = {}

    for index, team_name in enumerate(teams):
        name = (team_name or "").strip()
        rank_raw = ranks[index] if index < len(ranks) else ""
        kills_raw = kills[index] if index < len(kills) else ""
        players = []
        any_player = False
        for slot in PLAYER_SLOTS:
            name_raw = slots[slot]["name"][index] if index < len(slots[slot]["name"]) else ""
            kill_raw = slots[slot]["kills"][index] if index < len(slots[slot]["kills"]) else ""
            damage_raw = slots[slot]["damage"][index] if index < len(slots[slot]["damage"]) else ""
            if str(name_raw).strip() or str(kill_raw).strip() or str(damage_raw).strip():
                any_player = True
            players.append({"name_raw": name_raw, "kills_raw": kill_raw, "damage_raw": damage_raw})
        if not name and not str(rank_raw).strip() and not str(kills_raw).strip() and not any_player:
            continue

        errors = []
        warnings = []
        rank, rank_error = parse_rank(rank_raw)
        if rank_error:
            errors.append(rank_error)
        elif rank is not None:
            if rank in seen_ranks:
                errors.append(f"Duplicate rank #{rank}. Already assigned on row {seen_ranks[rank]}.")
            else:
                seen_ranks[rank] = index + 1

        team_kills, kills_error = parse_optional_int(kills_raw, "Team kills")
        if kills_error:
            errors.append(kills_error)
        elif team_kills is None:
            errors.append("Team kills are required.")
        if not name:
            errors.append("Team name is required.")

        parsed_players = []
        recorded = []
        for slot, raw in zip(PLAYER_SLOTS, players):
            p_name = str(raw["name_raw"]).strip() if str(raw["name_raw"]).strip() else None
            kill_value, kill_error = parse_optional_int(raw["kills_raw"], f"Player {slot} kills")
            damage_value, damage_error = parse_optional_int(raw["damage_raw"], f"Player {slot} damage")
            if kill_error:
                errors.append(kill_error)
            if damage_error:
                errors.append(damage_error)
            if kill_value is not None:
                recorded.append(kill_value)
            parsed_players.append({"slot": slot, "name": p_name, "kills": kill_value, "damage": damage_value})

        if team_kills is not None and len(recorded) == 4 and sum(recorded) != team_kills:
            warnings.append(
                f"Team kills ({team_kills}) do not equal the sum of player kills ({sum(recorded)}). "
                "Both values will be saved as entered."
            )
        key = name.lower()
        if name and key in seen:
            errors.append(f"Duplicate team row. '{name}' is listed more than once.")
        elif name:
            seen[key] = index + 1

        rows.append({
            "row_number": index + 1,
            "team_name": name,
            "rank": rank,
            "team_kills": team_kills,
            "players": parsed_players,
            "errors": errors,
            "warnings": warnings,
        })

    # Sort rows by Rank ascending (1, 2, 3...)
    rows.sort(
        key=lambda r: (
            0 if r.get("rank") is not None else 1,
            r.get("rank") if r.get("rank") is not None else 999999,
            r.get("row_number", 0)
        )
    )
    return rows


def _blocking_errors(rows, file_errors=None) -> list:
    messages = list(file_errors or [])
    for row in rows:
        for item in row.get("errors") or []:
            messages.append(f"Row {row.get('row_number')}: {item}")
    return messages


def save_score_rows(rows: list, tournament_id: int, match_id: int) -> dict:
    """Persist validated rows. Existing scores for the same team and match are replaced."""
    result = {
        "success": False,
        "inserted_count": 0,
        "updated_count": 0,
        "player_inserted_count": 0,
        "errors": [],
        "warnings": [],
    }

    match = query_db(
        "SELECT id, tournament_id FROM matches WHERE id = %s",
        (match_id,),
        one=True,
    )
    if not match or int(match["tournament_id"]) != int(tournament_id):
        result["errors"].append("The selected match does not belong to the selected tournament.")
        return result

    blocking = _blocking_errors(rows)
    if blocking:
        result["errors"] = blocking
        return result
    if not rows:
        result["errors"].append("No team results were submitted.")
        return result

    # Validate duplicate ranks
    seen_ranks = {}
    for r in rows:
        rk = r.get("rank")
        if rk is not None:
            if rk in seen_ranks:
                result["errors"].append(
                    f"Duplicate rank #{rk} detected for team '{r['team_name']}'. Every team must have a unique rank."
                )
            else:
                seen_ranks[rk] = r.get("row_number")
    if result["errors"]:
        return result

    # Sort rows by Rank ascending (1, 2, 3...)
    rows.sort(
        key=lambda r: (
            0 if r.get("rank") is not None else 1,
            r.get("rank") if r.get("rank") is not None else 999999,
            r.get("row_number", 0)
        )
    )

    registered = query_db(
        "SELECT id, team_name FROM teams WHERE tournament_id = %s",
        (tournament_id,),
    ) or []

    for row in rows:
        team_id, canonical_name, match_type, _ = find_best_team_match(row["team_name"], registered)
        if not team_id:
            result["errors"].append(
                f"Row {row['row_number']}: '{row['team_name']}' is not registered in this tournament."
            )
        else:
            row["_team_id"] = team_id
            if match_type in ("fuzzy_high", "candidate", "alphanumeric"):
                result["warnings"].append(
                    f"Row {row['row_number']}: '{row['team_name']}' was matched with registered team '{canonical_name}'."
                )

        result["warnings"].extend(
            f"Row {row['row_number']}: {item}" for item in (row.get("warnings") or [])
        )

    if result["errors"]:
        return result

    try:
        with get_db_cursor(commit=True, dictionary=True) as (cursor, conn):
            for row in rows:
                team_id = row["_team_id"]
                calc = calculate_match_points(row["rank"], row["team_kills"])
                cursor.execute(
                    "SELECT id FROM match_scores WHERE match_id = %s AND team_id = %s",
                    (match_id, team_id),
                )
                existing = cursor.fetchone()
                if existing:
                    cursor.execute(
                        """
                        UPDATE match_scores
                        SET rank = %s, rank_points = %s, kills = %s, kill_points = %s, total_points = %s
                        WHERE id = %s
                        """,
                        (
                            calc["rank"], calc["rank_points"], calc["kills"],
                            calc["kill_points"], calc["total_points"], existing["id"],
                        ),
                    )
                    result["updated_count"] += 1
                else:
                    cursor.execute(
                        """
                        INSERT INTO match_scores
                        (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            match_id, tournament_id, team_id, calc["rank"], calc["rank_points"],
                            calc["kills"], calc["kill_points"], calc["total_points"],
                        ),
                    )
                    result["inserted_count"] += 1

                roster = query_db(
                    "SELECT id, player_name, in_game_uid FROM team_players WHERE team_id = %s ORDER BY id ASC",
                    (team_id,),
                ) or []

                # Query existing player match scores for this match and team to preserve kills/damage if not in new import
                existing_player_scores = {
                    p["player_id"]: p
                    for p in query_db(
                        "SELECT player_id, player_name, kills, damage FROM player_match_scores WHERE match_id = %s AND team_id = %s",
                        (match_id, team_id),
                    ) or [] if p.get("player_id")
                }

                cursor.execute(
                    "DELETE FROM player_match_scores WHERE match_id = %s AND team_id = %s",
                    (match_id, team_id),
                )
                for slot, stats in enumerate(row["players"], start=1):
                    new_kills = stats.get("kills")
                    new_damage = stats.get("damage")
                    p_name_entered = stats.get("name")

                    if new_kills is None and new_damage is None and not p_name_entered:
                        continue

                    if slot > len(roster):
                        result["warnings"].append(
                            f"Row {row['row_number']}: Player {slot} has statistics, but this team has no registered player in slot {slot}. "
                            "That slot was not saved."
                        )
                        continue

                    player = roster[slot - 1]
                    if p_name_entered:
                        matched = next((p for p in roster if p["player_name"].lower() == p_name_entered.lower()), None)
                        if matched:
                            player = matched

                    prev_p = existing_player_scores.get(player["id"])
                    final_kills = new_kills if new_kills is not None else (prev_p.get("kills") if prev_p else None)
                    final_damage = new_damage if new_damage is not None else (prev_p.get("damage") if prev_p else None)

                    cursor.execute(
                        """
                        INSERT INTO player_match_scores
                        (match_id, tournament_id, team_id, player_id, player_name, in_game_uid, kills, damage)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            match_id, tournament_id, team_id, player["id"], player["player_name"],
                            player.get("in_game_uid"), final_kills, final_damage,
                        ),
                    )
                    result["player_inserted_count"] += 1

        recalculate_tournament_leaderboard(tournament_id)
        result["success"] = True
        app_logger.info(
            "Match %s scores saved: %s added, %s updated, %s player rows.",
            match_id, result["inserted_count"], result["updated_count"], result["player_inserted_count"],
        )
    except Exception as exc:
        error_logger.error(f"Error saving match scores: {exc}")
        result["errors"].append(str(exc))
        result["success"] = False

    return result


def import_match_scores_from_excel(file_path: str, tournament_id: int, match_id: int) -> dict:
    """Parse a workbook and save it only when every included row is valid."""
    parsed = parse_score_rows(file_path, tournament_id, match_id)
    if parsed["errors"]:
        return {
            "success": False,
            "inserted_count": 0,
            "updated_count": 0,
            "player_inserted_count": 0,
            "errors": parsed["errors"],
            "warnings": parsed["warnings"],
            "rows": parsed["rows"],
        }
    saved = save_score_rows(parsed["rows"], tournament_id, match_id)
    saved["rows"] = parsed["rows"]
    return saved
