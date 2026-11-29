import os
from flask import Blueprint, request, jsonify, session, send_from_directory, abort, render_template, url_for
from config import Config
from models import SupportTicket, Tournament
from utils.helper import login_required, admin_required, log_admin_activity, create_user_notification
from utils.validation import validate_image_upload, sanitize_filename_secure
from utils.logger import app_logger

support_bp = Blueprint("support", __name__, url_prefix="/support")

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_ATTACHMENT_EXTENSIONS = {"jpg", "jpeg", "png"}
MIN_SUBJECT_LENGTH = 5
MAX_SUBJECT_LENGTH = 200
MIN_DESCRIPTION_LENGTH = 20
MAX_DESCRIPTION_LENGTH = 2000


def notify_ticket_update(old_ticket: dict, updated_ticket: dict):
    """Notify ticket owner on status change and/or admin reply without duplicate alerts."""
    if not old_ticket or not updated_ticket:
        return
    user_id = updated_ticket.get("user_id")
    if not user_id:
        return

    code = updated_ticket.get("ticket_code")
    ticket_id = updated_ticket.get("ticket_id")
    link = url_for("support.ticket_detail_page", ticket_id=ticket_id)

    old_status = SupportTicket.display_status(old_ticket.get("status"))
    new_status = SupportTicket.display_status(updated_ticket.get("status"))
    old_reply = (old_ticket.get("admin_reply") or "").strip()
    new_reply = (updated_ticket.get("admin_reply") or "").strip()

    status_changed = new_status != old_status
    reply_changed = bool(new_reply and new_reply != old_reply)

    if not status_changed and not reply_changed:
        return

    if status_changed:
        if new_status == "Resolved":
            notif_type = "success"
            title = f"Ticket {code} Resolved"
        elif new_status == "Rejected":
            notif_type = "danger"
            title = f"Ticket {code} Rejected"
        else:
            notif_type = "info"
            title = f"Ticket {code} Status: {new_status}"

        if reply_changed:
            snippet = new_reply[:120] + ("..." if len(new_reply) > 120 else "")
            message = f"Your complaint status changed to {new_status}. Admin reply: {snippet}"
        else:
            message = f"Your complaint '{updated_ticket.get('subject')}' status is now {new_status}."
        create_user_notification(user_id, title, message, notif_type=notif_type, link=link)
    elif reply_changed:
        snippet = new_reply[:140] + ("..." if len(new_reply) > 140 else "")
        create_user_notification(
            user_id,
            f"Admin Replied on {code}",
            f"New response from admin: {snippet}",
            notif_type="info",
            link=link,
        )


def _serialize_ticket(ticket: dict, include_admin_fields: bool = True) -> dict:
    """Convert DB ticket dict into JSON-safe dictionary."""
    if not ticket:
        return {}
    data = dict(ticket)
    for dt_key in ("created_at", "updated_at", "resolved_at", "assigned_at", "changed_at"):
        if data.get(dt_key) is not None and hasattr(data[dt_key], "isoformat"):
            data[dt_key] = data[dt_key].isoformat()
    if not include_admin_fields:
        # Expose safe handler label to players without internal admin IDs/roles
        a_status = data.get("assignment_status")
        if a_status == "Main Admin":
            data["assigned_handler"] = "Main Admin"
        elif a_status == "Assigned" and data.get("assigned_admin_name"):
            data["assigned_handler"] = f"Tournament Admin ({data['assigned_admin_name']})"
        elif a_status == "Assigned":
            data["assigned_handler"] = "Tournament Admin"
        else:
            data["assigned_handler"] = "Main Admin Queue"
        data.pop("assigned_admin_id", None)
        data.pop("assigned_admin_role", None)
    return data


def _validate_ticket_submission(form_data, files_data) -> tuple[bool, dict, str]:
    """Server-side validation for player support ticket submission."""
    category = SupportTicket.normalize_category(form_data.get("category") or "")
    subject = (form_data.get("subject") or "").strip()
    description = (form_data.get("description") or "").strip()
    raw_tournament_id = (form_data.get("tournament_id") or "").strip()

    if category not in SupportTicket.CATEGORIES:
        return False, {}, f"Invalid category. Allowed categories: {', '.join(SupportTicket.CATEGORIES)}."

    if len(subject) < MIN_SUBJECT_LENGTH or len(subject) > MAX_SUBJECT_LENGTH:
        return False, {}, f"Subject must be between {MIN_SUBJECT_LENGTH} and {MAX_SUBJECT_LENGTH} characters."

    if len(description) < MIN_DESCRIPTION_LENGTH:
        return False, {}, f"Description must be at least {MIN_DESCRIPTION_LENGTH} characters."

    if len(description) > MAX_DESCRIPTION_LENGTH:
        return False, {}, f"Description cannot exceed {MAX_DESCRIPTION_LENGTH} characters."

    tournament_id = None
    if raw_tournament_id:
        try:
            tournament_id = int(raw_tournament_id)
        except (TypeError, ValueError):
            return False, {}, "Invalid tournament selection."
        tourney = Tournament.get_by_id(tournament_id)
        if not tourney:
            return False, {}, "Selected tournament does not exist."

    attachment_filename = None
    if files_data and "attachment" in files_data:
        file_obj = files_data["attachment"]
        if file_obj and file_obj.filename:
            ok, err_msg = validate_image_upload(
                file_obj,
                allowed_extensions=ALLOWED_ATTACHMENT_EXTENSIONS,
                max_size_bytes=MAX_ATTACHMENT_BYTES,
            )
            if not ok:
                return False, {}, err_msg
            os.makedirs(Config.SUPPORT_UPLOAD_DIR, exist_ok=True)
            attachment_filename = sanitize_filename_secure(file_obj.filename, prefix="ticket")
            file_obj.save(os.path.join(Config.SUPPORT_UPLOAD_DIR, attachment_filename))

    return True, {
        "category": category,
        "subject": subject,
        "description": description,
        "tournament_id": tournament_id,
        "attachment": attachment_filename,
    }, ""


# ==============================================================================
# PLAYER SUPPORT ROUTES
# ==============================================================================

@support_bp.route("", methods=["GET"])
@login_required
def support_page():
    """Render the Player Support & Dispute Center page."""
    user_id = session.get("user_id")
    tournaments = Tournament.get_all()
    tickets = SupportTicket.get_by_user(user_id)
    return render_template(
        "support.html",
        categories=SupportTicket.CATEGORIES,
        tournaments=tournaments,
        tickets=tickets,
    )


@support_bp.route("/ticket/<int:ticket_id>", methods=["GET"])
@login_required
def ticket_detail_page(ticket_id):
    """Render individual support ticket details page (strictly owner-only)."""
    user_id = session.get("user_id")
    ticket = SupportTicket.get_by_id(ticket_id)
    if not ticket:
        abort(404)
    if int(ticket["user_id"]) != int(user_id):
        abort(403)
    return render_template("support_details.html", ticket=ticket)


@support_bp.route("/categories", methods=["GET"])
def get_categories():
    """Return supported complaint categories."""
    return jsonify({"success": True, "categories": list(SupportTicket.CATEGORIES)})


@support_bp.route("/submit", methods=["POST"])
@login_required
def submit_ticket():
    """Submit a new player support complaint. Ignores any status/admin_reply fields."""
    user_id = session.get("user_id")
    payload = request.get_json(silent=True) if request.is_json else request.form

    ok, clean_data, error_msg = _validate_ticket_submission(payload, request.files)
    if not ok:
        return jsonify({"success": False, "message": error_msg}), 400

    try:
        ticket = SupportTicket.create(
            user_id=user_id,
            category=clean_data["category"],
            subject=clean_data["subject"],
            description=clean_data["description"],
            tournament_id=clean_data["tournament_id"],
            attachment=clean_data["attachment"],
        )
        app_logger.info(f"Support ticket created: {ticket['ticket_code']} by user_id={user_id}")
        create_user_notification(
            user_id,
            f"Ticket Submitted: {ticket['ticket_code']}",
            f"Your complaint '{ticket['subject']}' has been received and is Pending review.",
            notif_type="info",
            link=url_for("support.ticket_detail_page", ticket_id=ticket["ticket_id"]),
        )
        return jsonify({
            "success": True,
            "message": f"Complaint submitted successfully. Reference ID: {ticket['ticket_code']}",
            "ticket": _serialize_ticket(ticket, include_admin_fields=False),
        }), 201
    except Exception as exc:
        if clean_data.get("attachment"):
            saved_path = os.path.join(Config.SUPPORT_UPLOAD_DIR, clean_data["attachment"])
            if os.path.exists(saved_path):
                os.remove(saved_path)
        app_logger.error(f"Failed to create support ticket: {exc}")
        return jsonify({"success": False, "message": "Unable to submit complaint right now."}), 500


@support_bp.route("/my-tickets", methods=["GET"])
@login_required
def list_my_tickets():
    """Fetch all complaints belonging to the logged-in player."""
    user_id = session.get("user_id")
    tickets = SupportTicket.get_by_user(user_id)
    return jsonify({
        "success": True,
        "tickets": [_serialize_ticket(t, include_admin_fields=False) for t in tickets],
    })


@support_bp.route("/tickets/<int:ticket_id>", methods=["GET"])
@login_required
def get_my_ticket_detail(ticket_id):
    """Fetch individual complaint details (strictly owner-only)."""
    user_id = session.get("user_id")
    ticket = SupportTicket.get_by_id(ticket_id)
    if not ticket:
        return jsonify({"success": False, "message": "Ticket not found."}), 404

    if int(ticket["user_id"]) != int(user_id):
        return jsonify({"success": False, "message": "Access denied. You can only view your own tickets."}), 403

    return jsonify({
        "success": True,
        "ticket": _serialize_ticket(ticket, include_admin_fields=False),
    })


@support_bp.route("/attachment/<int:ticket_id>", methods=["GET"])
def get_ticket_attachment(ticket_id):
    """Serve ticket attachment only to ticket owner or authorized assigned admin."""
    is_admin = bool(session.get("admin_id"))
    user_id = session.get("user_id")
    if not is_admin and not user_id:
        abort(401)

    ticket = SupportTicket.get_by_id(ticket_id)
    if not ticket or not ticket.get("attachment"):
        abort(404)

    if is_admin:
        if not SupportTicket.can_admin_access(session.get("admin_id"), session.get("admin_role", "admin"), ticket):
            abort(403)
    elif int(ticket["user_id"]) != int(user_id):
        abort(403)

    return send_from_directory(Config.SUPPORT_UPLOAD_DIR, ticket["attachment"])


# ==============================================================================
# ADMIN SUPPORT ROUTES
# ==============================================================================

@support_bp.route("/admin/tickets", methods=["GET"])
@admin_required
def admin_list_tickets():
    """Fetch support complaints scoped to the authenticated admin/superadmin."""
    admin_id = session.get("admin_id")
    admin_role = session.get("admin_role", "admin")
    status = request.args.get("status", "").strip() or None
    category = request.args.get("category", "").strip() or None
    assignment_status = request.args.get("assignment_status", "").strip() or None
    search = request.args.get("q", "").strip() or None

    tickets = SupportTicket.get_all_admin(
        status=status,
        category=category,
        search=search,
        admin_id=admin_id,
        admin_role=admin_role,
        assignment_status=assignment_status,
    )
    return jsonify({
        "success": True,
        "tickets": [_serialize_ticket(t) for t in tickets],
        "allowed_statuses": list(SupportTicket.DISPLAY_STATUSES),
        "categories": list(SupportTicket.CATEGORIES),
    })


@support_bp.route("/admin/tickets/<int:ticket_id>", methods=["GET"])
@admin_required
def admin_get_ticket_detail(ticket_id):
    """Fetch individual complaint details for authorized admin/superadmin."""
    admin_id = session.get("admin_id")
    admin_role = session.get("admin_role", "admin")
    ticket = SupportTicket.get_by_id(ticket_id)
    if not ticket:
        return jsonify({"success": False, "message": "Ticket not found."}), 404
    if not SupportTicket.can_admin_access(admin_id, admin_role, ticket):
        return jsonify({"success": False, "message": "Access denied. Ticket is not assigned to you."}), 403

    return jsonify({
        "success": True,
        "ticket": _serialize_ticket(ticket),
        "history": [_serialize_ticket(h) for h in SupportTicket.get_history(ticket_id)],
    })


@support_bp.route("/admin/tickets/<int:ticket_id>/update", methods=["POST"])
@admin_required
def admin_update_ticket(ticket_id):
    """Update complaint status and save admin reply (scoped to authorized admin)."""
    admin_id = session.get("admin_id")
    admin_role = session.get("admin_role", "admin")
    ticket = SupportTicket.get_by_id(ticket_id)
    if not ticket:
        return jsonify({"success": False, "message": "Ticket not found."}), 404
    if not SupportTicket.can_admin_access(admin_id, admin_role, ticket):
        return jsonify({"success": False, "message": "Access denied. Ticket is not assigned to you."}), 403

    payload = request.get_json(silent=True) if request.is_json else request.form
    new_status = (payload.get("status") or "").strip()
    admin_reply = payload.get("admin_reply")

    if not SupportTicket.normalize_status(new_status):
        return jsonify({
            "success": False,
            "message": f"Invalid status. Allowed values: {', '.join(SupportTicket.DISPLAY_STATUSES)}.",
        }), 400

    if admin_reply is not None and not isinstance(admin_reply, str):
        return jsonify({"success": False, "message": "Invalid admin reply format."}), 400

    if isinstance(admin_reply, str) and len(admin_reply.strip()) > 4000:
        return jsonify({"success": False, "message": "Admin reply cannot exceed 4000 characters."}), 400

    updated = SupportTicket.update_by_admin(ticket_id, status=new_status, admin_reply=admin_reply, admin_id=admin_id)
    notify_ticket_update(ticket, updated)
    log_admin_activity(
        "Update Support Ticket",
        "Support",
        f"Updated ticket {updated['ticket_code']} -> status='{new_status}'"
    )
    return jsonify({
        "success": True,
        "message": f"Ticket {updated['ticket_code']} updated successfully.",
        "ticket": _serialize_ticket(updated),
    })
