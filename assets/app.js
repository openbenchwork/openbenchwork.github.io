(() => {
  "use strict";

  const searchInput = document.getElementById("tool-search");
  const clearButton = document.getElementById("search-clear");
  const resetButton = document.getElementById("reset-filters");
  const resultCount = document.getElementById("result-count");
  const emptyState = document.getElementById("empty-state");
  const chips = Array.from(document.querySelectorAll(".chip[data-filter]"));
  const sections = Array.from(document.querySelectorAll(".category-section"));
  const cards = Array.from(document.querySelectorAll(".tool-card"));

  if (!searchInput || !resultCount || !emptyState || !cards.length) {
    return;
  }

  const totalTools = cards.length;
  let activeFilter = "all";

  const normalize = (value) =>
    String(value)
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/\s+/g, " ")
      .trim();

  const searchIndex = new Map(
    cards.map((card) => [card, normalize(card.dataset.search || "")]),
  );

  function getSearchTerms() {
    const query = normalize(searchInput.value);
    return query ? query.split(" ") : [];
  }

  function syncChips() {
    for (const chip of chips) {
      const isActive = chip.dataset.filter === activeFilter;
      chip.classList.toggle("is-active", isActive);
      chip.setAttribute("aria-pressed", String(isActive));
    }
  }

  function applyFilters() {
    const terms = getSearchTerms();
    let visibleCount = 0;

    for (const card of cards) {
      const inCategory =
        activeFilter === "all" || card.dataset.category === activeFilter;
      const searchable = searchIndex.get(card) || "";
      const matchesTerms = terms.every((term) => searchable.includes(term));
      const isVisible = inCategory && matchesTerms;

      card.hidden = !isVisible;
      if (isVisible) {
        visibleCount += 1;
      }
    }

    for (const section of sections) {
      const hasVisibleCard = Array.from(
        section.querySelectorAll(".tool-card"),
      ).some((card) => !card.hidden);
      section.hidden = !hasVisibleCard;
    }

    resultCount.textContent = `Showing ${visibleCount} of ${totalTools} tools`;
    emptyState.hidden = visibleCount !== 0;
    if (clearButton) {
      clearButton.hidden = searchInput.value.length === 0;
    }
  }

  function clearSearch({ focus = true } = {}) {
    searchInput.value = "";
    applyFilters();
    if (focus) {
      searchInput.focus();
    }
  }

  function resetFilters() {
    activeFilter = "all";
    searchInput.value = "";
    syncChips();
    applyFilters();
    searchInput.focus();
  }

  searchInput.addEventListener("input", applyFilters);

  if (clearButton) {
    clearButton.addEventListener("click", () => clearSearch());
  }

  if (resetButton) {
    resetButton.addEventListener("click", resetFilters);
  }

  for (const chip of chips) {
    chip.addEventListener("click", () => {
      activeFilter = chip.dataset.filter || "all";
      syncChips();
      applyFilters();
    });
  }

  document.addEventListener("keydown", (event) => {
    const target = event.target;
    const isEditable =
      target instanceof HTMLElement &&
      (target.isContentEditable ||
        /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));

    if (
      event.key === "/" &&
      !isEditable &&
      !event.metaKey &&
      !event.ctrlKey &&
      !event.altKey
    ) {
      event.preventDefault();
      searchInput.focus();
      searchInput.select();
      return;
    }

    if (event.key === "Escape") {
      if (searchInput.value) {
        event.preventDefault();
        const active = document.activeElement;
        clearSearch({ focus: active === searchInput || active === clearButton });
      } else if (activeFilter !== "all") {
        event.preventDefault();
        activeFilter = "all";
        syncChips();
        applyFilters();
      } else if (document.activeElement === searchInput) {
        searchInput.blur();
      }
    }
  });

  window.addEventListener("pageshow", applyFilters);

  syncChips();
  applyFilters();
})();
