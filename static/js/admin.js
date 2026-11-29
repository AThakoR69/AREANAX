// ==========================================================================
// ArenaX — Admin Dashboard, Modal Stacking, Credentials, OCR & CSRF Helpers
// ==========================================================================

(function () {
  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  const origFetch = window.fetch;
  if (origFetch) {
    window.fetch = function (input, init = {}) {
      const method = (init.method || "GET").toUpperCase();
      if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
        const urlStr = typeof input === "string" ? input : (input && input.url) || "";
        const isSameOrigin = !urlStr.startsWith("http") || urlStr.startsWith(window.location.origin);
        if (isSameOrigin) {
          const token = getCsrfToken();
          if (token) {
            const headers = new Headers(init.headers || {});
            if (!headers.has("X-CSRFToken")) headers.set("X-CSRFToken", token);
            init = Object.assign({}, init, { headers });
          }
        }
      }
      return origFetch.call(this, input, init);
    };
  }
})();

document.addEventListener("DOMContentLoaded", function () {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";
  if (csrfToken) {
    document.querySelectorAll('form[method="post"], form[method="POST"]').forEach(function (form) {
      if (!form.querySelector('input[name="csrf_token"]')) {
        const hidden = document.createElement("input");
        hidden.type = "hidden";
        hidden.name = "csrf_token";
        hidden.value = csrfToken;
        form.appendChild(hidden);
      }
    });
  }
  // 0. RESPONSIVE OFF-CANVAS ADMIN SIDEBAR (Tablet & Mobile < 992px)
  const adminSidebar = document.getElementById("adminSidebar");
  const sidebarToggle = document.getElementById("adminSidebarToggle");
  const sidebarClose = document.getElementById("adminSidebarClose");
  const sidebarBackdrop = document.getElementById("adminSidebarBackdrop");

  function openAdminSidebar() {
    if (!adminSidebar) return;
    adminSidebar.classList.add("is-open");
    if (sidebarBackdrop) sidebarBackdrop.classList.add("is-visible");
    document.body.classList.add("admin-sidebar-open");
  }

  function closeAdminSidebar() {
    if (!adminSidebar) return;
    adminSidebar.classList.remove("is-open");
    if (sidebarBackdrop) sidebarBackdrop.classList.remove("is-visible");
    document.body.classList.remove("admin-sidebar-open");
  }

  if (sidebarToggle) sidebarToggle.addEventListener("click", openAdminSidebar);
  if (sidebarClose) sidebarClose.addEventListener("click", closeAdminSidebar);
  if (sidebarBackdrop) sidebarBackdrop.addEventListener("click", closeAdminSidebar);

  if (adminSidebar) {
    adminSidebar.querySelectorAll(".sidebar-menu a").forEach(function (link) {
      link.addEventListener("click", function () {
        if (window.innerWidth < 992) {
          closeAdminSidebar();
        }
      });
    });
  }

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeAdminSidebar();
  });

  // 1. MODAL REPARENTING FIX:
  // Move all .modal elements directly to document.body to prevent
  // them from being trapped inside .glass-panel (which has backdrop-filter)
  // or inside table cells (which have overflow-x: auto and clip modals).
  const modals = document.querySelectorAll(".modal");
  modals.forEach(function (modal) {
    if (modal.parentElement !== document.body) {
      document.body.appendChild(modal);
    }

    // Prevent clicks inside modal-content from bubbling up to backdrop
    const modalContent = modal.querySelector(".modal-content");
    if (modalContent) {
      modalContent.addEventListener("click", function (e) {
        e.stopPropagation();
      });
    }

    // Clean up backdrops and state when a modal is hidden
    modal.addEventListener("hidden.bs.modal", function () {
      const openModals = document.querySelectorAll(".modal.show");
      if (openModals.length === 0) {
        document.querySelectorAll(".modal-backdrop").forEach(function (b) {
          b.remove();
        });
        document.body.classList.remove("modal-open");
        document.body.style.removeProperty("overflow");
        document.body.style.removeProperty("padding-right");
      }
    });
  });
});

/**
 * Generates official format Room ID and Password for tournament custom rooms
 */
function generateCredentials(tourneyId, game) {
  const g = (game || "GAME").toUpperCase();
  let prefix = "AX-BGMI-";
  if (g.includes("FREE FIRE")) prefix = "AX-FF-";
  else if (g.includes("VALORANT")) prefix = "AX-VAL-";
  else if (g.includes("COD") || g.includes("CALL OF DUTY")) prefix = "AX-COD-";
  else if (g.includes("BGMI")) prefix = "AX-BGMI-";
  else prefix = "AX-" + g.substring(0, 4) + "-";

  const randomRoomNum = Math.floor(1000 + Math.random() * 9000);
  const randomPassNum = Math.floor(1000 + Math.random() * 9000);
  const newRoomId = prefix + randomRoomNum;
  const newRoomPass = "ARENA#" + randomPassNum;

  const idInput = document.getElementById("roomId_" + tourneyId);
  const passInput = document.getElementById("roomPass_" + tourneyId);

  if (idInput) idInput.value = newRoomId;
  if (passInput) passInput.value = newRoomPass;

  const statusMsg = document.getElementById("credFeedback_" + tourneyId);
  if (statusMsg) {
    statusMsg.innerHTML = `
      <div class="alert alert-info alert-dismissible fade show small py-2 mt-2 mb-0" role="alert">
        <i class="bi bi-dice-5-fill me-1"></i> Generated: <strong>${newRoomId}</strong> / <strong>${newRoomPass}</strong>.
        Click <strong>Save & Schedule</strong> or <strong>Broadcast Now</strong> to apply.
        <button type="button" class="btn-close btn-close-white py-2" data-bs-dismiss="alert"></button>
      </div>`;
  }
}

/**
 * Toggle password visibility inside modals
 */
function toggleModalPassword(inputId, iconId) {
  const input = document.getElementById(inputId);
  const icon = document.getElementById(iconId);
  if (!input || !icon) return;

  if (input.type === "password") {
    input.type = "text";
    icon.classList.replace("bi-eye", "bi-eye-slash");
  } else {
    input.type = "password";
    icon.classList.replace("bi-eye-slash", "bi-eye");
  }
}

/**
 * AJAX Form Submission for Room Credentials and Scheduling
 */
function submitCredentialForm(event, form, tourneyId, actionType) {
  event.preventDefault();

  const submitButtons = form.querySelectorAll("button[type='submit']");
  submitButtons.forEach(btn => {
    btn.disabled = true;
    btn.classList.add("btn-loading");
  });

  const feedbackDiv = document.getElementById("credFeedback_" + tourneyId);
  if (feedbackDiv) {
    feedbackDiv.innerHTML = `
      <div class="alert alert-info small py-2 mt-2 mb-0">
        <span class="spinner-border spinner-border-sm me-2"></span> Processing credentials & scheduling...
      </div>`;
  }

  const formData = new FormData(form);
  if (actionType) {
    formData.set("action_type", actionType);
  }

  fetch(form.action, {
    method: "POST",
    body: formData,
    headers: {
      "X-Requested-With": "XMLHttpRequest"
    }
  })
    .then(response => {
      if (!response.ok) {
        return response.json().then(err => Promise.reject(err)).catch(() => {
          throw new Error("HTTP " + response.status + ": Server encountered an error.");
        });
      }
      return response.json();
    })
    .then(data => {
      if (data.success) {
        if (feedbackDiv) {
          feedbackDiv.innerHTML = `
            <div class="alert alert-success small py-2 mt-2 mb-0">
              <i class="bi bi-check-circle-fill me-1"></i> ${data.message}
            </div>`;
        }

        // Update the table row room badge if present
        const roomBadge = document.getElementById("roomBadge_" + tourneyId);
        if (roomBadge) {
          if (data.room_release_status === "Released") {
            roomBadge.className = "badge bg-success";
            roomBadge.innerHTML = '<i class="bi bi-broadcast me-1"></i>Released';
          } else if (data.room_release_status === "Scheduled") {
            roomBadge.className = "badge bg-primary";
            roomBadge.innerHTML = '<i class="bi bi-clock-history me-1"></i>Scheduled';
          } else {
            roomBadge.className = "badge bg-warning bg-opacity-25 text-warning border border-warning border-opacity-50";
            roomBadge.innerHTML = 'Saved (Locked)';
          }
        }

        // Auto-close modal after brief delay
        setTimeout(() => {
          const modalEl = document.getElementById("credModal" + tourneyId);
          if (modalEl) {
            const modalInstance = bootstrap.Modal.getInstance(modalEl);
            if (modalInstance) modalInstance.hide();
          }
          submitButtons.forEach(btn => {
            btn.disabled = false;
            btn.classList.remove("btn-loading");
          });
        }, 1200);
      } else {
        throw new Error(data.message || "Failed to process credentials.");
      }
    })
    .catch(error => {
      if (feedbackDiv) {
        feedbackDiv.innerHTML = `
          <div class="alert alert-danger small py-2 mt-2 mb-0">
            <i class="bi bi-exclamation-triangle-fill me-1"></i> ${error.message || error}
          </div>`;
      }
      submitButtons.forEach(btn => {
        btn.disabled = false;
        btn.classList.remove("btn-loading");
      });
    });
}

/**
 * Fetch and toggle email logs for a tournament inside modal
 */
function toggleEmailLogs(tourneyId) {
  const container = document.getElementById("emailLogsContainer_" + tourneyId);
  if (!container) return;

  if (container.style.display !== "none") {
    container.style.display = "none";
    return;
  }

  container.style.display = "block";
  container.innerHTML = '<div class="text-center py-2 text-muted small"><span class="spinner-border spinner-border-sm me-1"></span> Loading email logs...</div>';

  fetch(`/admin/tournaments/${tourneyId}/email-logs`, {
    headers: { "X-Requested-With": "XMLHttpRequest" }
  })
    .then(r => r.json())
    .then(data => {
      if (data.success && data.logs && data.logs.length > 0) {
        let html = '<div class="table-responsive mt-2" style="max-height: 160px; overflow-y: auto;"><table class="table table-sm table-dark small mb-0"><thead><tr><th>Recipient</th><th>Team</th><th>Status</th><th>Time</th></tr></thead><tbody>';
        data.logs.forEach(l => {
          const stClass = l.status === 'Sent' ? 'text-success' : (l.status === 'Failed' ? 'text-danger' : 'text-warning');
          html += `<tr><td>${l.recipient_email}</td><td>${l.team_name || '-'}</td><td class="${stClass} fw-bold">${l.status}</td><td>${l.sent_at || l.created_at || '-'}</td></tr>`;
        });
        html += '</tbody></table></div>';
        container.innerHTML = html;
      } else {
        container.innerHTML = '<div class="alert alert-secondary small py-2 mt-2 mb-0 text-muted">No email dispatch logs found for this tournament yet.</div>';
      }
    })
    .catch(err => {
      container.innerHTML = '<div class="alert alert-danger small py-2 mt-2 mb-0">Failed to load logs: ' + err.message + '</div>';
    });
}

/**
 * AJAX Form Submission for Match Lifecycle State Updates
 */
function submitMatchStatusForm(event, form, matchId) {
  event.preventDefault();

  const submitBtn = form.querySelector("button[type='submit']");
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.classList.add("btn-loading");
  }

  const formData = new FormData(form);

  fetch(form.action, {
    method: "POST",
    body: formData,
    headers: {
      "X-Requested-With": "XMLHttpRequest"
    }
  })
    .then(r => {
      if (!r.ok) {
        return r.json().then(e => Promise.reject(e)).catch(() => {
          throw new Error("HTTP " + r.status);
        });
      }
      return r.json();
    })
    .then(data => {
      if (data.success) {
        const badgeEl = document.getElementById("matchStatusBadge_" + matchId);
        if (badgeEl) {
          if (data.status === "Live") {
            badgeEl.className = "badge bg-danger";
            badgeEl.innerHTML = '<i class="bi bi-record-fill me-1 animate-pulse"></i>Live';
          } else if (data.status === "Completed") {
            badgeEl.className = "badge bg-secondary";
            badgeEl.innerHTML = '<i class="bi bi-check-circle me-1"></i>Completed';
          } else if (data.status === "Cancelled") {
            badgeEl.className = "badge bg-dark text-muted";
            badgeEl.innerHTML = 'Cancelled';
          } else {
            badgeEl.className = "badge bg-primary";
            badgeEl.innerHTML = data.status;
          }
        }

        const modalEl = document.getElementById("statusModal" + matchId);
        if (modalEl) {
          const instance = bootstrap.Modal.getInstance(modalEl);
          if (instance) instance.hide();
        }
      }
    })
    .catch(err => {
      alert("Error updating match status: " + (err.message || err));
    })
    .finally(() => {
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.classList.remove("btn-loading");
      }
    });
}

/**
 * OCR Dynamic Row Insertion Helper (existing functionality preserved)
 */
function addOcrRow() {
  const tableBody = document.getElementById("ocr-rows-container");
  if (!tableBody) return;

  const currentCount = tableBody.querySelectorAll("tr").length + 1;
  const newRow = document.createElement("tr");
  newRow.innerHTML = `
    <td><input type="number" name="rank[]" class="form-control cyber-input text-center" value="${currentCount}" required></td>
    <td><input type="text" name="team_name[]" class="form-control cyber-input" placeholder="Team Name" required></td>
    <td><input type="number" name="kills[]" class="form-control cyber-input text-center" value="0" required></td>
    <td class="text-center"><button type="button" class="btn btn-sm btn-danger" onclick="this.closest('tr').remove()"><i class="bi bi-trash"></i></button></td>
  `;
  tableBody.appendChild(newRow);
}
