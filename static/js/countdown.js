// ==========================================================================
// ArenaX — Tournament Countdown Timers
// ==========================================================================

function initCountdown(targetDateStr, targetTimeStr, elementId) {
  const container = document.getElementById(elementId);
  if (!container) return;

  const target = new Date(`${targetDateStr}T${targetTimeStr}`).getTime();

  function update() {
    const now = new Date().getTime();
    const distance = target - now;

    if (distance < 0) {
      container.innerHTML = `<span class="badge bg-danger text-uppercase px-3 py-2">LIVE / COMPLETED</span>`;
      return;
    }

    const days = Math.floor(distance / (1000 * 60 * 60 * 24));
    const hours = Math.floor((distance % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
    const minutes = Math.floor((distance % (1000 * 60 * 60)) / (1000 * 60));
    const seconds = Math.floor((distance % (1000 * 60)) / 1000);

    container.innerHTML = `
      <div class="d-inline-flex gap-2 text-center font-monospace">
        <div class="bg-dark px-2 py-1 rounded border border-secondary"><span class="text-cyan fw-bold">${days}</span><small class="d-block text-muted" style="font-size:10px;">D</small></div>
        <div class="bg-dark px-2 py-1 rounded border border-secondary"><span class="text-cyan fw-bold">${hours}</span><small class="d-block text-muted" style="font-size:10px;">H</small></div>
        <div class="bg-dark px-2 py-1 rounded border border-secondary"><span class="text-cyan fw-bold">${minutes}</span><small class="d-block text-muted" style="font-size:10px;">M</small></div>
        <div class="bg-dark px-2 py-1 rounded border border-secondary"><span class="text-pink fw-bold">${seconds}</span><small class="d-block text-muted" style="font-size:10px;">S</small></div>
      </div>
    `;
  }

  update();
  setInterval(update, 1000);
}
