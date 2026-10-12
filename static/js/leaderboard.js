// ==========================================================================
// ArenaX — Live Leaderboard Auto-Refresh (5-Second Polling)
// ==========================================================================

function initLiveLeaderboard(tournamentId) {
  if (!tournamentId) return;

  const tableBody = document.getElementById("leaderboard-body");
  const refreshIndicator = document.getElementById("live-indicator");

  async function fetchStandings() {
    try {
      if (refreshIndicator) refreshIndicator.classList.add("text-pink");
      const res = await fetch(`/leaderboard/live/${tournamentId}`);
      if (!res.ok) return;

      const data = await res.json();
      if (!data.standings || !tableBody) return;

      renderLeaderboard(data.standings);
    } catch (err) {
      console.warn("Live leaderboard fetch error:", err);
    } finally {
      if (refreshIndicator) {
        setTimeout(() => refreshIndicator.classList.remove("text-pink"), 600);
      }
    }
  }

  function renderLeaderboard(standings) {
    if (standings.length === 0) {
      tableBody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No match scores submitted yet.</td></tr>`;
      return;
    }

    let html = "";
    standings.forEach((row, idx) => {
      let rankClass = "rank-other";
      if (row.final_rank === 1) rankClass = "rank-1";
      else if (row.final_rank === 2) rankClass = "rank-2";
      else if (row.final_rank === 3) rankClass = "rank-3";

      html += `
        <tr>
          <td><div class="rank-badge ${rankClass}">#${row.final_rank}</div></td>
          <td>
            <div class="d-flex align-items-center gap-2">
              <span class="fw-bold text-white">${row.team_name}</span>
            </div>
          </td>
          <td class="text-center">${row.matches_played}</td>
          <td class="text-center text-cyan fw-bold">${row.total_kills}</td>
          <td class="text-center">${row.total_kill_points}</td>
          <td class="text-center">${row.total_rank_points}</td>
          <td class="text-center"><span class="total-points-badge">${row.total_points}</span></td>
        </tr>
      `;
    });

    tableBody.innerHTML = html;
  }

  // Poll every 5 seconds
  setInterval(fetchStandings, 5000);
}
