(() => {
  "use strict";

  const SYNONYMS = {
    lost: "missing",
    lose: "missing",
    loses: "missing",
    losing: "missing",
    loss: "missing",
    losses: "missing",
    missing: "missing",
    misses: "missing",
    missed: "missing",
    miss: "missing",
    absent: "missing",
    disappear: "missing",
    disappears: "missing",
    disappeared: "missing",
    disappearing: "missing",
    vanish: "missing",
    vanishes: "missing",
    vanished: "missing",
    delete: "missing",
    deletes: "missing",
    deleted: "missing",
    deleting: "missing",
    deletion: "missing",
    rows: "row",
    columns: "column",
    column: "column",
    pandas: "pandas",
    dataframe: "pandas",
    dataframes: "pandas",
    rag: "retrieval",
    retrievals: "retrieval",
    embeddings: "embedding",
    embedding: "embedding",
    torch: "pytorch",
    pytorch: "pytorch",
    vectors: "vector",
    tokenizers: "tokenizer",
    tokens: "token",
    token: "token",
    upgrades: "upgrade",
    upgraded: "upgrade",
    upgrading: "upgrade",
    versions: "version",
    version: "version",
    changes: "change",
    changed: "change",
    changing: "change",
    shifts: "shift",
    shifted: "shift",
    shifting: "shift",
    fails: "fail",
    failed: "fail",
    failing: "fail",
    failure: "fail",
    failures: "fail",
    errors: "error",
    error: "error",
    duplicates: "duplicate",
    duplicate: "duplicate",
    duplicated: "duplicate",
    double: "duplicate",
    twice: "duplicate",
    repeated: "duplicate",
    repeats: "duplicate",
    guards: "guardrail",
    guardrail: "guardrail",
    guardrails: "guardrail",
    checkpoints: "checkpoint",
    images: "image",
    photos: "image",
    pdfs: "pdf",
    gpus: "gpu",
    wheels: "wheel",
    optimisers: "optimizer",
    optimiser: "optimizer",
    optimizers: "optimizer",
    optimizer: "optimizer",
    parameters: "parameter",
    params: "parameter",
    check: "check",
    checks: "check",
    checker: "check",
    checking: "check",
    silently: "silent",
    quietly: "silent",
    wrong: "wrong",
    restoring: "restore",
    restored: "restore",
    restores: "restore",
    backups: "backup",
    resuming: "resume",
    resumed: "resume",
    resumes: "resume",
    training: "training",
    train: "training",
    serving: "serving",
    serve: "serving",
    inference: "serving",
    agent: "agent",
    agents: "agent",
    dependency: "dependency",
    dependencies: "dependency",
  };

  function canonicalToken(raw) {
    const base = String(raw).toLowerCase();
    if (Object.prototype.hasOwnProperty.call(SYNONYMS, base)) {
      return SYNONYMS[base];
    }
    if (base.length > 4 && base.endsWith("ies")) {
      return `${base.slice(0, -3)}y`;
    }
    if (base.length > 4 && base.endsWith("ing")) {
      return base.slice(0, -3);
    }
    if (base.length > 4 && base.endsWith("ed")) {
      return base.slice(0, -2);
    }
    if (base.length > 3 && base.endsWith("s") && !base.endsWith("ss")) {
      return base.slice(0, -1);
    }
    return base;
  }

  function tokenize(value) {
    const normalized = String(value)
      .toLowerCase()
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/scikit[- ]?learn/g, "scikit learn")
      .replace(/sklearn/g, "scikit learn")
      .replace(/huggingface/g, "hugging face");
    const words = normalized.match(/[a-z0-9]+/g) || [];
    return words.map(canonicalToken);
  }

  function setupCopyButtons() {
    document.querySelectorAll("[data-copy-target]").forEach((button) => {
      const target = document.getElementById(button.dataset.copyTarget || "");
      if (!target) {
        return;
      }
      button.addEventListener("click", async () => {
        const text = target.textContent || "";
        let copied = false;
        try {
          if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(text);
            copied = true;
          }
        } catch {
          copied = false;
        }
        if (!copied) {
          const selection = window.getSelection();
          if (selection) {
            const range = document.createRange();
            range.selectNodeContents(target);
            selection.removeAllRanges();
            selection.addRange(range);
            try {
              copied = document.execCommand("copy");
            } catch {
              copied = false;
            }
            selection.removeAllRanges();
          }
        }
        button.textContent = copied ? "Copied" : "Select & copy";
        window.setTimeout(() => {
          button.textContent = "Copy";
        }, 2000);
      });
    });
  }

  setupCopyButtons();

  const searchInput = document.getElementById("check-search");
  const clearButton = document.getElementById("search-clear");
  const resetButton = document.getElementById("reset-filters");
  const resultCount = document.getElementById("result-count");
  const emptyState = document.getElementById("empty-state");
  const subjectSelect = document.getElementById("subject-filter");
  const capabilitySelect = document.getElementById("capability-filter");
  const problemButtons = Array.from(document.querySelectorAll("[data-problem-filter]"));
  const sections = Array.from(document.querySelectorAll(".problem-section"));
  const segments = Array.from(document.querySelectorAll(".distribution-seg"));
  const cards = Array.from(document.querySelectorAll(".tool-card"));

  if (
    !searchInput ||
    !resultCount ||
    !emptyState ||
    !subjectSelect ||
    !capabilitySelect ||
    !problemButtons.length ||
    !cards.length
  ) {
    return;
  }

  const totalChecks = cards.length;
  const problemValues = new Set(
    problemButtons
      .map((button) => button.dataset.problemFilter || "all")
      .filter((value) => value !== "all"),
  );
  const subjectValues = new Set(
    Array.from(subjectSelect.options).map((option) => option.value),
  );
  const capabilityValues = new Set(
    Array.from(capabilitySelect.options).map((option) => option.value),
  );
  const cardIndex = cards.map((el) => ({
    el,
    tokens: [...new Set(tokenize(el.dataset.search || ""))],
  }));

  const params = new URLSearchParams(window.location.search);
  const requestedProblem = params.get("problem") || "all";
  const requestedSubject = params.get("subject") || "all";
  const requestedCapability = params.get("capability") || "all";
  const state = {
    q: params.get("q") || "",
    problem: problemValues.has(requestedProblem) ? requestedProblem : "all",
    subject: subjectValues.has(requestedSubject) ? requestedSubject : "all",
    capability: capabilityValues.has(requestedCapability) ? requestedCapability : "all",
  };

  searchInput.value = state.q;
  subjectSelect.value = state.subject;
  capabilitySelect.value = state.capability;

  function syncProblemButtons() {
    for (const button of problemButtons) {
      const isActive = (button.dataset.problemFilter || "all") === state.problem;
      button.classList.toggle("is-active", isActive);
      button.setAttribute("aria-pressed", String(isActive));
    }
  }

  function cardMatches(record, terms) {
    if (state.problem !== "all" && record.el.dataset.problem !== state.problem) {
      return false;
    }
    if (state.subject !== "all" && record.el.dataset.category !== state.subject) {
      return false;
    }
    const capabilities = (record.el.dataset.capabilities || "").split(/\s+/);
    if (state.capability !== "all" && !capabilities.includes(state.capability)) {
      return false;
    }
    return terms.every((term) =>
      record.tokens.some(
        (token) => token === term || (term.length >= 4 && token.startsWith(term)),
      ),
    );
  }

  function applyFilters() {
    const terms = tokenize(state.q);
    let visible = 0;

    for (const record of cardIndex) {
      const show = cardMatches(record, terms);
      record.el.hidden = !show;
      if (show) {
        visible += 1;
      }
    }

    for (const section of sections) {
      const sectionCards = Array.from(section.querySelectorAll(".tool-card"));
      const visibleInSection = sectionCards.filter((card) => !card.hidden).length;
      section.hidden = visibleInSection === 0;
      const count = section.querySelector(".problem-count");
      if (count) {
        const total = sectionCards.length;
        const unit = total === 1 ? "check" : "checks";
        count.textContent =
          visibleInSection === total
            ? `${total} ${unit}`
            : `${visibleInSection} of ${total} ${unit}`;
      }
    }

    resultCount.textContent = `Showing ${visible} of ${totalChecks} checks`;
    emptyState.hidden = visible !== 0;
    if (clearButton) {
      clearButton.hidden = searchInput.value.length === 0;
    }
    syncProblemButtons();
  }

  function updateUrl() {
    const query = new URLSearchParams();
    if (state.q.trim()) {
      query.set("q", state.q.trim());
    }
    if (state.problem !== "all") {
      query.set("problem", state.problem);
    }
    if (state.subject !== "all") {
      query.set("subject", state.subject);
    }
    if (state.capability !== "all") {
      query.set("capability", state.capability);
    }
    const search = query.toString();
    const next =
      window.location.pathname + (search ? `?${search}` : "") + window.location.hash;
    window.history.replaceState(null, "", next);
  }

  function resetFilters({ focus = true } = {}) {
    state.q = "";
    state.problem = "all";
    state.subject = "all";
    state.capability = "all";
    searchInput.value = "";
    subjectSelect.value = "all";
    capabilitySelect.value = "all";
    applyFilters();
    updateUrl();
    if (focus) {
      searchInput.focus();
    }
  }

  function clearSearch({ focus = true } = {}) {
    state.q = "";
    searchInput.value = "";
    applyFilters();
    updateUrl();
    if (focus) {
      searchInput.focus();
    }
  }

  searchInput.addEventListener("input", () => {
    state.q = searchInput.value;
    applyFilters();
    updateUrl();
  });

  if (clearButton) {
    clearButton.addEventListener("click", () => clearSearch());
  }

  if (resetButton) {
    resetButton.addEventListener("click", () => resetFilters());
  }

  for (const button of problemButtons) {
    button.addEventListener("click", () => {
      state.problem = button.dataset.problemFilter || "all";
      applyFilters();
      updateUrl();
    });
  }

  subjectSelect.addEventListener("change", () => {
    state.subject = subjectSelect.value;
    applyFilters();
    updateUrl();
  });

  capabilitySelect.addEventListener("change", () => {
    state.capability = capabilitySelect.value;
    applyFilters();
    updateUrl();
  });

  for (const segment of segments) {
    segment.addEventListener("click", (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
        return;
      }
      event.preventDefault();
      state.problem = segment.dataset.problem || "all";
      applyFilters();
      updateUrl();
    });
  }

  document.addEventListener("keydown", (event) => {
    const target = event.target;
    const isEditable =
      target instanceof HTMLElement &&
      (target.isContentEditable ||
        /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
    const isSelect = target instanceof HTMLElement && target.tagName === "SELECT";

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

    if (event.key === "Escape" && !isSelect) {
      const hasSecondaryFilter =
        state.problem !== "all" || state.subject !== "all" || state.capability !== "all";
      if (searchInput.value) {
        event.preventDefault();
        const active = document.activeElement;
        clearSearch({ focus: active === searchInput || active === clearButton });
      } else if (hasSecondaryFilter) {
        event.preventDefault();
        resetFilters({ focus: document.activeElement === searchInput });
      } else if (document.activeElement === searchInput) {
        searchInput.blur();
      }
    }
  });

  window.addEventListener("pageshow", applyFilters);

  applyFilters();
  updateUrl();
})();
