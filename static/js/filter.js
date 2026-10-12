// ==========================================================================
// ArenaX — Filter Utilities
// ==========================================================================

function filterByGame(gameName) {
  const url = new URL(window.location.href);
  url.searchParams.set("game", gameName);
  window.location.href = url.toString();
}

function filterByStatus(statusName) {
  const url = new URL(window.location.href);
  url.searchParams.set("status", statusName);
  window.location.href = url.toString();
}
