// ==========================================================================
// ArenaX — Main Core JS v2.0
// Preloader · Live Clock · Theme Switcher · Navbar Scroll · Section Animations · CSRF
// ==========================================================================

(function () {
  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  // Automatically attach X-CSRFToken to same-origin mutating fetch() calls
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

  document.addEventListener("DOMContentLoaded", () => {
    const token = getCsrfToken();
    if (token) {
      document.querySelectorAll('form[method="post"], form[method="POST"]').forEach((form) => {
        if (!form.querySelector('input[name="csrf_token"]')) {
          const hidden = document.createElement("input");
          hidden.type = "hidden";
          hidden.name = "csrf_token";
          hidden.value = token;
          form.appendChild(hidden);
        }
      });
    }
  });
})();

document.addEventListener("DOMContentLoaded", () => {

  // ── 1. Hide Preloader ──────────────────────────────────────────────────
  const preloader = document.getElementById("page-preloader");
  if (preloader) {
    setTimeout(() => {
      preloader.classList.add("fade-out");
      setTimeout(() => preloader.remove(), 400);
    }, 300);
  }

  // ── 2. Live Server Clock ───────────────────────────────────────────────
  function updateClock() {
    const clockElem = document.getElementById("live-server-clock");
    if (!clockElem) return;
    const now = new Date();
    let h = now.getHours(), m = now.getMinutes(), s = now.getSeconds();
    const ampm = h >= 12 ? "PM" : "AM";
    h = h % 12 || 12;
    clockElem.textContent = `${h}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')} ${ampm} IST`;
  }
  updateClock();
  setInterval(updateClock, 1000);

  // ── 3. Dark/Light Theme Toggle ─────────────────────────────────────────
  const themeToggleBtn = document.getElementById("theme-toggle");
  if (themeToggleBtn) {
    // Read stored theme (html attr already set via inline script in <head>)
    const stored = localStorage.getItem("arenax-theme") || "dark";
    updateThemeIcon(stored);

    themeToggleBtn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      const next = current === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", next);
      document.documentElement.setAttribute("data-bs-theme", next);
      localStorage.setItem("arenax-theme", next);
      updateThemeIcon(next);
    });
  }

  function updateThemeIcon(theme) {
    const icon = document.getElementById("theme-icon");
    if (icon) {
      icon.className = theme === "light" ? "bi bi-moon-fill" : "bi bi-sun-fill";
    }
  }

  // ── 4. Navbar Scroll Effect ────────────────────────────────────────────
  const navbar = document.getElementById("main-navbar");
  if (navbar) {
    const onScroll = () => {
      navbar.classList.toggle("scrolled", window.scrollY > 40);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll(); // run once on load
  }

  // ── 5. Section Reveal Animations (IntersectionObserver) ───────────────
  const animObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          animObserver.unobserve(entry.target); // fire once only
        }
      });
    },
    { threshold: 0.12 }
  );
  document.querySelectorAll(".section-animate").forEach(el => animObserver.observe(el));

  // ── 6. Dismiss flash alerts automatically after 6s ────────────────────
  document.querySelectorAll(".alert.fade.show").forEach(alert => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 6000);
  });

  // ── 7. Active nav link highlight ──────────────────────────────────────
  const currentPath = window.location.pathname;
  document.querySelectorAll(".nav-link").forEach(link => {
    const href = link.getAttribute("href");
    if (href && href !== "/" && currentPath.startsWith(href)) {
      link.classList.add("active");
    } else if (href === "/" && currentPath === "/") {
      link.classList.add("active");
    }
  });

  // ── 8. Close mobile hamburger menu after selecting a link ─────────────
  const navbarCollapse = document.getElementById("navbarContent");
  if (navbarCollapse && typeof bootstrap !== "undefined") {
    navbarCollapse.querySelectorAll("a.nav-link, a.btn, a.dropdown-item").forEach(link => {
      link.addEventListener("click", () => {
        if (window.innerWidth < 992 && navbarCollapse.classList.contains("show")) {
          const bsCollapse = bootstrap.Collapse.getOrCreateInstance(navbarCollapse);
          bsCollapse.hide();
        }
      });
    });
  }

});
