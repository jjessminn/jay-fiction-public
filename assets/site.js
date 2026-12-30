(function () {
  const THEME_KEY = "jay-theme";
  const FONT_KEY = "jay-font";
  const AGE_KEY = "jay-age-ok";
  const FONT_STEPS = [1, 1.15, 1.3, 1.5, 1.75];

  function ageAllowed() {
    try {
      return localStorage.getItem(AGE_KEY) === "yes";
    } catch (e) {
      return false;
    }
  }

  function showAgeGate() {
    const gate = document.querySelector("[data-age-gate]");
    const leaveScreen = document.querySelector("[data-age-leave-screen]");
    if (!gate) return;
    if (ageAllowed()) {
      document.documentElement.classList.remove("age-pending");
      gate.hidden = true;
      if (leaveScreen) leaveScreen.hidden = true;
      return;
    }
    document.documentElement.classList.add("age-pending");
    gate.hidden = false;
    const yes = gate.querySelector("[data-age-yes]");
    const leave = gate.querySelector("[data-age-leave]");
    if (yes) {
      yes.addEventListener("click", function () {
        try { localStorage.setItem(AGE_KEY, "yes"); } catch (e) {}
        document.documentElement.classList.remove("age-pending");
        gate.hidden = true;
      });
    }
    if (leave) {
      leave.addEventListener("click", function () {
        gate.hidden = true;
        if (leaveScreen) leaveScreen.hidden = false;
      });
    }
  }

  showAgeGate();

  function currentTheme() {
    return localStorage.getItem(THEME_KEY) || "light";
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.textContent = theme === "dark" ? "Light mode" : "Dark mode";
      btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    });
  }

  function currentFontIndex() {
    const raw = localStorage.getItem(FONT_KEY);
    if (raw === null) return 1;
    const stored = Number(raw);
    if (Number.isInteger(stored) && stored >= 0 && stored < FONT_STEPS.length) return stored;
    return 1;
  }

  function applyFont(index) {
    const clamped = Math.max(0, Math.min(FONT_STEPS.length - 1, index));
    document.documentElement.style.setProperty("--read-size", FONT_STEPS[clamped] + "rem");
    localStorage.setItem(FONT_KEY, String(clamped));
  }

  applyTheme(currentTheme());
  applyFont(currentFontIndex());

  document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      applyTheme(currentTheme() === "dark" ? "light" : "dark");
    });
  });

  document.querySelectorAll("[data-font-smaller]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      applyFont(currentFontIndex() - 1);
    });
  });
  document.querySelectorAll("[data-font-bigger]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      applyFont(currentFontIndex() + 1);
    });
  });

  const grid = document.querySelector("[data-library-grid]");
  if (!grid) return;

  const cards = Array.from(grid.querySelectorAll("[data-story-card]"));
  const countEl = document.querySelector("[data-result-count]");
  const emptyEl = document.querySelector("[data-empty]");
  const state = { genre: "All", rating: "All", tag: "All" };

  function setPressed(group, value) {
    document.querySelectorAll('[data-filter="' + group + '"]').forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-value") === value ? "true" : "false");
    });
  }

  function applyFilters() {
    let shown = 0;
    cards.forEach(function (card) {
      const genres = (card.getAttribute("data-genres") || "").split("|");
      const tags = (card.getAttribute("data-tags") || "").split("|");
      const rating = card.getAttribute("data-rating");
      const genreOk = state.genre === "All" || genres.indexOf(state.genre) !== -1;
      const ratingOk = state.rating === "All" || rating === state.rating;
      const tagOk = state.tag === "All" || tags.indexOf(state.tag) !== -1;
      const visible = genreOk && ratingOk && tagOk;
      card.hidden = !visible;
      if (visible) shown += 1;
    });
    if (countEl) countEl.textContent = shown + (shown === 1 ? " story" : " stories");
    if (emptyEl) emptyEl.hidden = shown !== 0;
  }

  document.querySelectorAll("[data-filter]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const group = btn.getAttribute("data-filter");
      const value = btn.getAttribute("data-value");
      state[group] = value;
      setPressed(group, value);
      applyFilters();
      if (group === "tag") {
        const tagBlock = document.querySelector(".tag-block");
        const summary = tagBlock && tagBlock.querySelector("summary");
        if (summary) summary.textContent = value === "All" ? "Choose a tag" : "Tag: " + value;
      }
    });
  });

  const clearBtn = document.querySelector("[data-clear-filters]");
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      state.genre = "All";
      state.rating = "All";
      state.tag = "All";
      setPressed("genre", "All");
      setPressed("rating", "All");
      setPressed("tag", "All");
      applyFilters();
      const tagBlock = document.querySelector(".tag-block");
      if (tagBlock) {
        tagBlock.open = false;
        const summary = tagBlock.querySelector("summary");
        if (summary) summary.textContent = "Choose a tag";
      }
    });
  }

  applyFilters();
})();
