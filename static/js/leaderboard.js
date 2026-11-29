// ==========================================================================
// ArenaX — Live Leaderboard Auto-Refresh (5-Second Polling) (Update 6.0)
// ==========================================================================

function initLiveLeaderboard(tournamentId, viewMode = 'overall', isSingleMatch = false) {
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

      renderLeaderboard(data.standings, data.is_single_match ?? isSingleMatch);
    } catch (err) {
      console.warn("Live leaderboard fetch error:", err);
    } finally {
      if (refreshIndicator) {
        setTimeout(() => refreshIndicator.classList.remove("text-pink"), 600);
      }
    }
  }

  function renderLeaderboard(standings, singleMatchFlag) {
    const isOverall = (viewMode === 'overall');
    const colCount = isOverall ? 7 : 6;
    if (standings.length === 0) {
      tableBody.innerHTML = `<tr><td colspan="${colCount}" class="text-center py-4 text-muted">No match scores submitted yet.</td></tr>`;
      return;
    }

    let html = "";
    standings.forEach((row) => {
      let rankClass = "rank-other";
      if (row.final_rank === 1) rankClass = "rank-1";
      else if (row.final_rank === 2) rankClass = "rank-2";
      else if (row.final_rank === 3) rankClass = "rank-3";

      const logoUrl = row.logo_url || '/static/images/default_team.png';
      const trophy = (row.final_rank === 1 && (viewMode === 'match' || singleMatchFlag)) 
        ? '<span class="winner-trophy me-1" title="Match Winner">🏆</span>' 
        : '';
      const winsDisplay = row.wins_display || `${row.winner_term || 'WWCD'} × ${row.wins || 0}`;

      const winsTd = isOverall
        ? `<td class="text-center" data-label="Wins"><span class="badge bg-elevated border border-subtle text-cyan px-2 py-1 fw-bold wins-badge">${winsDisplay}</span></td>`
        : '';

      html += `
        <tr style="cursor: pointer;" onclick="showTeamDetails(${row.team_id}, ${tournamentId})">
          <td><div class="rank-badge ${rankClass}">#${row.final_rank}</div></td>
          <td>
            <div class="d-flex align-items-center gap-2">
              <img src="${logoUrl}" alt="${row.team_name}" style="width: 40px; height: 40px; border-radius: 6px; object-fit: cover; border: 1px solid #00f0ff;">
              <span class="fw-bold team-row-name">${trophy}${row.team_name}</span>
            </div>
          </td>
          ${winsTd}
          <td class="text-center text-cyan fw-bold" data-label="Total Kills">${row.total_kills}</td>
          <td class="text-center pts-col" data-label="Kill Pts">${row.total_kill_points}</td>
          <td class="text-center pts-col" data-label="Placement Pts">${row.total_rank_points}</td>
          <td class="text-center" data-label="Total Points"><span class="total-points-badge">${row.total_points}</span></td>
        </tr>
      `;
    });

    tableBody.innerHTML = html;
  }

  // Poll every 5 seconds
  setInterval(fetchStandings, 5000);
}
