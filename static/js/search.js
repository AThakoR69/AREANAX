// ==========================================================================
// ArenaX — Live Search & Filter Helper
// ==========================================================================

document.addEventListener("DOMContentLoaded", () => {
  const searchInput = document.getElementById("tournament-search-input");
  const cardsContainer = document.getElementById("tournaments-container");

  if (searchInput && cardsContainer) {
    searchInput.addEventListener("input", (e) => {
      const term = e.target.value.toLowerCase().trim();
      const cards = cardsContainer.querySelectorAll(".tournament-card-item");

      cards.forEach((card) => {
        const title = card.getAttribute("data-title")?.toLowerCase() || "";
        const game = card.getAttribute("data-game")?.toLowerCase() || "";
        if (title.includes(term) || game.includes(term)) {
          card.style.display = "block";
        } else {
          card.style.display = "none";
        }
      });
    });
  }
});
