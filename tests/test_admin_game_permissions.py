import pytest
from app import create_app
from models import Admin, Tournament, AdminAssignment
from utils.db import execute_db, query_db

@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as test_client:
        with app.app_context():
            yield test_client

def login_as_superadmin(client):
    with client.session_transaction() as sess:
        sess["admin_logged_in"] = True
        sess["admin_id"] = 1
        sess["admin_role"] = "superadmin"
        sess["admin_username"] = "superadmin"

def test_admin_game_permissions_workflow(client):
    """
    Test suite for game-specific admin permissions:
    1. Super Admin creates Admin with Free Fire only.
    2. Admin is permitted for Free Fire, denied for BGMI and CODM.
    3. Admin tries creating BGMI tournament -> Denied.
    4. Super Admin updates Admin to include BGMI.
    5. Admin can now manage BGMI tournaments.
    6. Super Admin has unrestricted access across all games.
    """
    login_as_superadmin(client)

    # Clean up any previous test admin
    test_user = "test_game_admin_1"
    existing = query_db("SELECT id FROM admins WHERE username = %s", (test_user,), one=True)
    if existing:
        execute_db("DELETE FROM admin_tournament_assignments WHERE admin_id = %s", (existing["id"],))
        execute_db("DELETE FROM admins WHERE id = %s", (existing["id"],))

    # 1. Super Admin creates Admin with only Free Fire
    resp = client.post("/admin/administrators/create", data={
        "username": test_user,
        "email": "test_game_admin_1@arenax.com",
        "password": "Password123!",
        "role": "admin",
        "can_create_tournaments": "1",
        "allowed_games": ["Free Fire"]
    }, follow_redirects=True)
    assert resp.status_code == 200

    admin_record = Admin.get_by_email_or_username(test_user)
    assert admin_record is not None
    admin_id = admin_record["id"]
    assert admin_record["allowed_games"] == "Free Fire"

    # Verify model checks
    allowed_games = Admin.get_allowed_games(admin_id, "admin")
    assert allowed_games == ["Free Fire"]
    assert Admin.can_manage_game(admin_id, "admin", "Free Fire") is True
    assert Admin.can_manage_game(admin_id, "admin", "BGMI") is False
    assert Admin.can_manage_game(admin_id, "admin", "Call of Duty: Mobile") is False

    # 2. Login as the newly created Admin
    with client.session_transaction() as sess:
        sess["admin_logged_in"] = True
        sess["admin_id"] = admin_id
        sess["admin_role"] = "admin"
        sess["admin_username"] = test_user

    # 3. Admin attempts to create BGMI tournament -> Denied
    resp_bgmi = client.post("/admin/tournaments/add", data={
        "title": "Unauthorized BGMI Tourney",
        "game": "BGMI",
        "description": "Should fail",
        "prize_pool": "1000",
        "entry_fee": "0",
        "slots": "20",
        "match_format": "1",
        "match_date": "2026-12-01",
        "match_time": "18:00"
    }, follow_redirects=True)
    assert resp_bgmi.status_code == 200
    assert b"Access denied. You are not authorized to create tournaments for BGMI" in resp_bgmi.data

    # 4. Admin creates Free Fire tournament -> Allowed
    resp_ff = client.post("/admin/tournaments/add", data={
        "title": "Authorized Free Fire Tourney",
        "game": "Free Fire",
        "description": "Should succeed",
        "prize_pool": "1000",
        "entry_fee": "0",
        "slots": "12",
        "match_format": "1",
        "match_date": "2026-12-01",
        "match_time": "18:00"
    }, follow_redirects=True)
    assert resp_ff.status_code == 200
    assert b"created successfully" in resp_ff.data

    created_ff = query_db("SELECT id, game FROM tournaments WHERE title = %s", ("Authorized Free Fire Tourney",), one=True)
    assert created_ff is not None
    ff_tourney_id = created_ff["id"]

    # 5. Super Admin updates Admin to also allow BGMI
    login_as_superadmin(client)
    resp_update = client.post(f"/admin/administrators/{admin_id}/edit-assignments", data={
        "can_create_tournaments": "1",
        "allowed_games": ["Free Fire", "BGMI"]
    }, follow_redirects=True)
    assert resp_update.status_code == 200

    admin_record_updated = Admin.get_by_id(admin_id)
    allowed_updated = Admin.get_allowed_games(admin_id, "admin")
    assert "Free Fire" in allowed_updated
    assert "BGMI" in allowed_updated
    assert "Call of Duty: Mobile" not in allowed_updated
    assert Admin.can_manage_game(admin_id, "admin", "BGMI") is True

    # 6. Test Super Admin unrestricted access
    assert Admin.can_manage_game(1, "superadmin", "BGMI") is True
    assert Admin.can_manage_game(1, "superadmin", "Free Fire") is True
    assert Admin.can_manage_game(1, "superadmin", "Call of Duty: Mobile") is True
    assert Admin.can_manage_game(1, "superadmin", "AnyOtherGame") is True

    # Clean up test tournament and admin
    execute_db("DELETE FROM matches WHERE tournament_id = %s", (ff_tourney_id,))
    execute_db("DELETE FROM admin_tournament_assignments WHERE admin_id = %s", (admin_id,))
    execute_db("DELETE FROM tournaments WHERE id = %s", (ff_tourney_id,))
    execute_db("DELETE FROM admins WHERE id = %s", (admin_id,))

def test_create_admin_validation_no_games(client):
    """Admin creation should require at least one game selected if not superadmin."""
    login_as_superadmin(client)
    test_user = "test_no_games_admin"
    execute_db("DELETE FROM admins WHERE username = %s OR email = %s", (test_user, "test_no_games@arenax.com"))

    resp = client.post("/admin/administrators/create", data={
        "username": test_user,
        "email": "test_no_games@arenax.com",
        "password": "Password123!",
        "role": "admin",
        "can_create_tournaments": "1",
        "allowed_games": []
    }, follow_redirects=True)
    assert b"Please select at least one allowed game" in resp.data

    existing = Admin.get_by_email_or_username(test_user)
    assert existing is None
