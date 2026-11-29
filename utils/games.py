"""
Central game configuration helpers for ArenaX.

Active titles, squad capacities, roster sizes, and player roles live in
config.Config so they are not scattered as hardcoded strings.
"""
from flask import url_for
from config import Config


class RegistrationCapacityError(Exception):
    """Raised when a tournament has no remaining squad slots."""


class DuplicateRegistrationError(Exception):
    """Raised when the same user or UID is already registered."""


def canonicalize_game(game_name: str) -> str:
    """Maps aliases to the stored tournament.game ENUM value."""
    if not game_name:
        return ""
    key = game_name.strip().lower()
    aliases = {
        "bgmi": "BGMI",
        "pubg": "BGMI",
        "pubg mobile": "BGMI",
        "pubg mobile / bgmi": "BGMI",
        "battlegrounds mobile india": "BGMI",
        "free fire": "Free Fire",
        "free fire max": "Free Fire",
        "free fire / free fire max": "Free Fire",
        "ff": "Free Fire",
        "call of duty": "Call of Duty: Mobile",
        "call of duty: mobile": "Call of Duty: Mobile",
        "call of duty: mobile (codm)": "Call of Duty: Mobile",
        "call of duty mobile (codm)": "Call of Duty: Mobile",
        "call of duty mobile": "Call of Duty: Mobile",
        "codm": "Call of Duty: Mobile",
        "cod": "Call of Duty: Mobile",
        "valorant": "Valorant",
    }
    return aliases.get(key, game_name.strip())


def is_active_game(game_name: str) -> bool:
    canonical = canonicalize_game(game_name)
    return canonical in Config.ACTIVE_GAMES


def get_slot_limit(game_name: str) -> int:
    canonical = canonicalize_game(game_name)
    limits = getattr(Config, "GAME_SLOT_LIMITS", {})
    if canonical in limits:
        return int(limits[canonical])
    for key, value in limits.items():
        if canonicalize_game(key) == canonical:
            return int(value)
    return 20


def apply_game_slot_capacity(game_name: str, requested_slots=None) -> int:
    """Caps requested slots at the game-wise maximum; defaults to that maximum."""
    maximum = get_slot_limit(game_name)
    if requested_slots is None or requested_slots == "":
        return maximum
    try:
        requested = int(requested_slots)
    except (TypeError, ValueError):
        return maximum
    if requested < 1:
        return maximum
    return min(requested, maximum)


def get_roster_size(game_name: str, tournament=None) -> int:
    if tournament and tournament.get("roster_size"):
        try:
            size = int(tournament["roster_size"])
            if size > 0:
                return size
        except (TypeError, ValueError):
            pass
    canonical = canonicalize_game(game_name)
    sizes = getattr(Config, "GAME_ROSTER_SIZE", {})
    return int(sizes.get(canonical, 4))


def get_player_roles(game_name: str) -> list:
    canonical = canonicalize_game(game_name)
    roles_map = getattr(Config, "GAME_PLAYER_ROLES", {})
    if canonical in roles_map:
        return list(roles_map[canonical])
    for key, roles in roles_map.items():
        if canonicalize_game(key) == canonical:
            return list(roles)
    return ["IGL", "Assaulter", "Support", "Sniper"]


def get_game_winner_term(game_name: str) -> str:
    """
    Returns the official winning terminology per game (Update 6.0):
    - Free Fire / Free Fire MAX: BOOYAH!
    - PUBG Mobile / BGMI: WWCD
    - Call of Duty Mobile (CODM): VICTORY
    """
    canonical = canonicalize_game(game_name)
    if canonical == "Free Fire":
        return "BOOYAH!"
    elif canonical == "BGMI":
        return "WWCD"
    elif canonical == "Call of Duty: Mobile":
        return "VICTORY"
    return "VICTORY"


def format_game_wins(game_name: str, win_count: int) -> str:
    """Formats win count with game-specific terminology, e.g. 'WWCD × 2'."""
    term = get_game_winner_term(game_name)
    count = int(win_count or 0)
    return f"{term} × {count}"


def team_logo_filename(logo_image: str) -> str:
    if not logo_image or str(logo_image).strip() in ("", "None"):
        return Config.DEFAULT_TEAM_LOGO
    raw = str(logo_image).replace("\\", "/")
    # Block path traversal BEFORE splitting
    if ".." in raw:
        return Config.DEFAULT_TEAM_LOGO
    name = raw.split("/")[-1]
    if name.startswith("."):
        return Config.DEFAULT_TEAM_LOGO
    return name


def team_logo_url(logo_image: str) -> str:
    filename = team_logo_filename(logo_image)
    default_name = Config.DEFAULT_TEAM_LOGO
    try:
        if filename == default_name:
            return url_for("static", filename=f"images/{default_name}")
        return url_for("static", filename=f"uploads/teams/{filename}")
    except RuntimeError:
        if filename == default_name:
            return f"/static/images/{default_name}"
        return f"/static/uploads/teams/{filename}"


def game_format_note(game_name: str) -> str:
    canonical = canonicalize_game(game_name)
    notes = getattr(Config, "GAME_FORMAT_NOTES", {})
    return notes.get(canonical, "Configurable squad tournament format.")


def get_game_maps(game_name: str) -> list:
    """Returns official map pool for the given game."""
    canonical = canonicalize_game(game_name)
    maps_map = getattr(Config, "GAME_MAPS", {})
    if canonical in maps_map:
        return list(maps_map[canonical])
    for key, maps in maps_map.items():
        if canonicalize_game(key) == canonical:
            return list(maps)
    return ["Erangel"]


def validate_game_map(game_name: str, map_name: str) -> bool:
    """Validates that a map belongs to the selected game."""
    if not map_name or str(map_name).strip() in ("", "None"):
        return True
    valid_maps = get_game_maps(game_name)
    return map_name.strip().lower() in [m.lower() for m in valid_maps]


def get_winner_term(game_name: str) -> str:
    """Returns the game-specific winning terminology (e.g. BOOYAH!, WWCD, VICTORY)."""
    canonical = canonicalize_game(game_name)
    terms = {
        "Free Fire": "BOOYAH!",
        "BGMI": "WWCD",
        "Call of Duty: Mobile": "VICTORY",
    }
    return terms.get(canonical, "VICTORY")

