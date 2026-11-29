// ==========================================================================
// ArenaX Support & Dispute System — Player UI JavaScript (Part 2)
// ==========================================================================

(function () {
  const MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024;
  const ALLOWED_EXTENSIONS = ["jpg", "jpeg", "png"];
  const MIN_DESC = 20;
  const MAX_DESC = 2000;

  function getStatusMeta(status) {
    const normalized = (status || "").trim();
    switch (normalized) {
      case "Open":
      case "Pending":
        return { label: "Pending", cls: "status-badge-pending", icon: "bi-hourglass-split" };
      case "In Progress":
      case "Under Review":
        return { label: "Under Review", cls: "status-badge-review", icon: "bi-search" };
      case "Resolved":
        return { label: "Resolved", cls: "status-badge-resolved", icon: "bi-check-circle-fill" };
      case "Closed":
      case "Rejected":
        return { label: "Rejected", cls: "status-badge-rejected", icon: "bi-x-circle-fill" };
      default:
        return { label: normalized || "Pending", cls: "status-badge-pending", icon: "bi-info-circle" };
    }
  }

  function showToast(message, type = "success") {
    const container = document.getElementById("supportToastContainer");
    if (!container) return;

    const toast = document.createElement("div");
    toast.className = `support-toast ${type === "success" ? "toast-success" : "toast-error"}`;
    const icon = type === "success" ? "bi-check-circle-fill" : "bi-exclamation-triangle-fill";
    toast.innerHTML = `
      <i class="bi ${icon} mt-1"></i>
      <div class="flex-grow-1">${escapeHtml(message)}</div>
    `;
    container.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 0.25s ease";
      setTimeout(() => toast.remove(), 260);
    }, 4500);
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString("en-GB", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  }

  function renderTicketsTable(tickets) {
    const tbody = document.getElementById("myTicketsBody");
    const tableWrap = document.getElementById("myTicketsTableWrap");
    const emptyState = document.getElementById("myTicketsEmptyState");
    const countBadge = document.getElementById("myTicketsCountBadge");

    if (countBadge) {
      countBadge.textContent = `${tickets.length} ${tickets.length === 1 ? "Ticket" : "Tickets"}`;
    }

    if (!tbody || !tableWrap || !emptyState) return;

    if (!tickets || tickets.length === 0) {
      tbody.innerHTML = "";
      tableWrap.classList.add("d-none");
      emptyState.classList.remove("d-none");
      return;
    }

    emptyState.classList.add("d-none");
    tableWrap.classList.remove("d-none");

    tbody.innerHTML = tickets
      .map((t) => {
        const meta = getStatusMeta(t.status);
        const tournamentName = t.tournament_title ? escapeHtml(t.tournament_title) : '<span class="text-muted">General / None</span>';
        const replyPreview = t.admin_reply
          ? `<span class="text-white small">${escapeHtml(t.admin_reply.length > 55 ? t.admin_reply.slice(0, 55) + "..." : t.admin_reply)}</span>`
          : '<span class="text-muted small fst-italic">No reply yet</span>';

        const handlerDisplay = escapeHtml(t.assigned_handler || "Main Admin Queue");

        return `
          <tr>
            <td class="text-muted small fw-bold">#${t.ticket_id}</td>
            <td><span class="ticket-code-pill">${escapeHtml(t.ticket_code)}</span></td>
            <td><span class="badge bg-elevated border border-subtle text-cyan">${escapeHtml(t.category)}</span></td>
            <td class="fw-semibold text-white">${escapeHtml(t.subject)}</td>
            <td class="small text-secondary">${tournamentName}</td>
            <td class="small text-cyan">${handlerDisplay}</td>
            <td class="small text-secondary text-nowrap">${formatDate(t.created_at)}</td>
            <td>
              <span class="support-status-badge ${meta.cls}">
                <i class="bi ${meta.icon}"></i>${meta.label}
              </span>
            </td>
            <td>${replyPreview}</td>
            <td class="text-end">
              <a href="/support/ticket/${t.ticket_id}" class="btn btn-outline btn-sm py-1 px-2 text-nowrap">
                <i class="bi bi-eye me-1"></i>View Details
              </a>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  async function refreshMyTickets() {
    try {
      const res = await fetch("/support/my-tickets", {
        headers: { Accept: "application/json" },
      });
      if (!res.ok) return;
      const data = await res.json();
      if (data.success) {
        renderTicketsTable(data.tickets || []);
      }
    } catch (err) {
      console.warn("Unable to refresh support tickets:", err);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("supportTicketForm");
    const descInput = document.getElementById("supportDescription");
    const descCounter = document.getElementById("descCharCount");
    const fileInput = document.getElementById("supportAttachment");
    const fileHint = document.getElementById("attachmentFileHint");
    const submitBtn = document.getElementById("supportSubmitBtn");
    const createdBanner = document.getElementById("ticketCreatedBanner");
    const createdCodeEl = document.getElementById("generatedTicketCode");

    if (descInput && descCounter) {
      const updateCounter = () => {
        const len = descInput.value.trim().length;
        descCounter.textContent = `${len} / ${MAX_DESC} characters`;
        descCounter.classList.toggle("text-warning", len > 0 && len < MIN_DESC);
        descCounter.classList.toggle("text-cyan", len >= MIN_DESC && len <= MAX_DESC);
      };
      descInput.addEventListener("input", updateCounter);
      updateCounter();
    }

    if (fileInput && fileHint) {
      fileInput.addEventListener("change", () => {
        const file = fileInput.files && fileInput.files[0];
        if (!file) {
          fileHint.textContent = "Optional: JPG, JPEG, or PNG up to 5 MB.";
          fileHint.className = "small text-muted mt-2 mb-0";
          return;
        }
        const ext = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
        if (!ALLOWED_EXTENSIONS.includes(ext)) {
          showToast("Invalid file format. Only JPG, JPEG, and PNG images are allowed.", "error");
          fileInput.value = "";
          fileHint.textContent = "Optional: JPG, JPEG, or PNG up to 5 MB.";
          return;
        }
        if (file.size > MAX_ATTACHMENT_BYTES) {
          showToast("Attachment exceeds the maximum 5 MB limit.", "error");
          fileInput.value = "";
          fileHint.textContent = "Optional: JPG, JPEG, or PNG up to 5 MB.";
          return;
        }
        const sizeKb = (file.size / 1024).toFixed(1);
        fileHint.textContent = `Selected: ${file.name} (${sizeKb} KB)`;
        fileHint.className = "small text-cyan mt-2 mb-0";
      });
    }

    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();

        const category = (document.getElementById("supportCategory")?.value || "").trim();
        const subject = (document.getElementById("supportSubject")?.value || "").trim();
        const description = (descInput?.value || "").trim();
        const file = fileInput?.files?.[0];

        if (!category) {
          showToast("Please select a complaint category.", "error");
          return;
        }
        if (subject.length < 5 || subject.length > 200) {
          showToast("Subject must be between 5 and 200 characters.", "error");
          return;
        }
        if (description.length < MIN_DESC) {
          showToast(`Description must be at least ${MIN_DESC} characters.`, "error");
          return;
        }
        if (description.length > MAX_DESC) {
          showToast(`Description cannot exceed ${MAX_DESC} characters.`, "error");
          return;
        }
        if (file) {
          const ext = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
          if (!ALLOWED_EXTENSIONS.includes(ext)) {
            showToast("Only JPG, JPEG, and PNG screenshots are allowed.", "error");
            return;
          }
          if (file.size > MAX_ATTACHMENT_BYTES) {
            showToast("Screenshot size cannot exceed 5 MB.", "error");
            return;
          }
        }

        const originalHtml = submitBtn.innerHTML;
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status"></span>Submitting...';

        try {
          const formData = new FormData(form);
          const res = await fetch("/support/submit", {
            method: "POST",
            body: formData,
            headers: { Accept: "application/json" },
          });
          const data = await res.json();

          if (!res.ok || !data.success) {
            showToast(data.message || "Could not submit your complaint.", "error");
            return;
          }

          const ticketCode = data.ticket?.ticket_code || "";
          if (createdBanner && createdCodeEl && ticketCode) {
            createdCodeEl.textContent = ticketCode;
            createdBanner.classList.remove("d-none");
          }

          showToast(`Complaint submitted! Ticket ID: ${ticketCode}`, "success");
          form.reset();
          if (descCounter) descCounter.textContent = `0 / ${MAX_DESC} characters`;
          if (fileHint) {
            fileHint.textContent = "Optional: JPG, JPEG, or PNG up to 5 MB.";
            fileHint.className = "small text-muted mt-2 mb-0";
          }

          await refreshMyTickets();
        } catch (err) {
          showToast("Network error while submitting complaint. Please try again.", "error");
        } finally {
          submitBtn.disabled = false;
          submitBtn.innerHTML = originalHtml;
        }
      });
    }
  });
})();
