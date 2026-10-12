// ==========================================================================
// ArenaX — Notifications Handler
// ==========================================================================

function markNotificationAsRead(notifId, element) {
  fetch(`/notifications/${notifId}/read`, { method: "POST" })
    .then(res => res.json())
    .then(data => {
      if (data.success && element) {
        element.classList.remove("unread");
        element.style.opacity = "0.7";
      }
    })
    .catch(err => console.error("Error marking notification:", err));
}
