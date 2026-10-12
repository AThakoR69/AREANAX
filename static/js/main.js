// ==========================================================================
// ArenaX — Main Core JS (Preloader, Live Clock, Theme Switcher)
// ==========================================================================

document.addEventListener("DOMContentLoaded", () => {
  // 1. Hide Preloader
  const preloader = document.getElementById("page-preloader");
  if (preloader) {
    setTimeout(() => {
      preloader.classList.add("fade-out");
      setTimeout(() => preloader.remove(), 300);
    }, 300);
  }

  // 2. Live Server Clock
  function updateClock() {
    const clockElem = document.getElementById("live-server-clock");
    if (clockElem) {
      const now = new Date();
      let hours = now.getHours();
      let minutes = now.getMinutes();
      let seconds = now.getSeconds();
      const ampm = hours >= 12 ? "PM" : "AM";
      hours = hours % 12 || 12;
      minutes = minutes < 10 ? "0" + minutes : minutes;
      seconds = seconds < 10 ? "0" + seconds : seconds;
      clockElem.innerText = `${hours}:${minutes}:${seconds} ${ampm} IST`;
    }
  }
  updateClock();
  setInterval(updateClock, 1000);

  // 3. Dark/Light Theme Toggle
  const themeToggleBtn = document.getElementById("theme-toggle");
  if (themeToggleBtn) {
    const currentTheme = localStorage.getItem("arenax-theme") || "dark";
    document.documentElement.setAttribute("data-theme", currentTheme);
    updateThemeIcon(currentTheme);

    themeToggleBtn.addEventListener("click", () => {
      const activeTheme = document.documentElement.getAttribute("data-theme");
      const newTheme = activeTheme === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", newTheme);
      localStorage.setItem("arenax-theme", newTheme);
      updateThemeIcon(newTheme);
    });
  }

  function updateThemeIcon(theme) {
    const icon = document.getElementById("theme-icon");
    if (icon) {
      icon.className = theme === "light" ? "bi bi-moon-fill" : "bi bi-sun-fill";
    }
  }
});
