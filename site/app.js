const REPO = "https://github.com/Students-of-Local/project-90";
const THEME_KEY = "p90-theme";
const PAGE_SIZE = 25;
const STATUS_POLL_MS = 60000;
let CATALOG = null;
let lastCatalogSignature = "";
let lastStatus = null;
let statusFilter = "all";
let domainFilter = "all";
let visibleLimit = PAGE_SIZE;

function initTheme() {
  const root = document.documentElement;
  const btn = document.getElementById("theme-toggle");
  const mq = window.matchMedia("(prefers-color-scheme: dark)");

  const effective = () => {
    const saved = root.getAttribute("data-theme");
    if (saved === "dark" || saved === "light") return saved;
    return mq.matches ? "dark" : "light";
  };

  const syncLabel = () => {
    if (!btn) return;
    const isDark = effective() === "dark";
    const label = isDark ? "Switch to light mode" : "Switch to dark mode";
    btn.setAttribute("aria-pressed", String(isDark));
    btn.setAttribute("aria-label", label);
    btn.setAttribute("title", label);
    const sunIcon = btn.querySelector(".theme-icon-sun");
    const moonIcon = btn.querySelector(".theme-icon-moon");
    if (sunIcon) sunIcon.toggleAttribute("hidden", !isDark);
    if (moonIcon) moonIcon.toggleAttribute("hidden", isDark);
  };

  try {
    const stored = localStorage.getItem(THEME_KEY);
    if (stored === "dark" || stored === "light") {
      root.setAttribute("data-theme", stored);
    }
  } catch {
    // Ignore storage errors in private browsing.
  }

  syncLabel();
  mq.addEventListener("change", syncLabel);

  if (btn) {
    btn.addEventListener("click", () => {
      const next = effective() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try {
        localStorage.setItem(THEME_KEY, next);
      } catch {
        // Ignore storage errors in private browsing.
      }
      syncLabel();
    });
  }
}

initTheme();

const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[c],
  );

function buildSearchHaystack(item) {
  return [
    item.id,
    item.title,
    item.scope,
    item.domain,
    item.checker,
    item.fulfilled_by_skill || "",
    item.lfm3_head || "",
    item.preferred_script_lang || "",
    ...(item.tags || []),
  ]
    .join(" ")
    .toLowerCase();
}

function scoreTask(item, query) {
  const q = query.trim().toLowerCase();
  if (!q) return item.p90_certified ? 10 : item.status === "external" ? 3 : 1;
  const hay = item._hay || buildSearchHaystack(item);
  const idLower = item._idLower || String(item.id || "").toLowerCase();
  const tokens = q.split(/[^a-z0-9]+/).filter((t) => t.length >= 2);
  let s = 0;
  if (idLower === q) s += 100;
  else if (idLower.includes(q)) s += 40;
  if (hay.includes(q)) s += 25;
  for (const t of tokens) {
    const stem = t.length >= 4 && t.endsWith("s") ? t.slice(0, -1) : t;
    if (hay.includes(t)) s += 12;
    else if (stem.length >= 3 && hay.includes(stem)) s += 7;
  }
  return s > 0 ? s + (item.p90_certified ? 8 : 0) : 0;
}

function renderRow(item) {
  const statusLabel = item.p90_certified
    ? `${item.evidence.bare_passed}/${item.evidence.bare_total} → ${item.evidence.distilled_passed}/${item.evidence.distilled_total} · 0 fail`
    : item.status === "external"
      ? "Sibling repo"
      : "Awaiting test";
  const statusCls = item.p90_certified ? "ok" : "planned";

  const metrics = item.evidence
    ? `<div class="row-metrics">Skill: ${esc(item.fulfilled_by_skill)} &middot; ${esc(item.evidence.short_model)} (${item.evidence.disk_size_gb} GB) &middot; ${Math.round(item.evidence.avg_latency_ms)} ms &middot; Security + ClamAV scanned</div>`
    : item.lfm3_head || item.preferred_script_lang
      ? `<div class="row-metrics">${[
          item.lfm3_head,
          item.preferred_script_lang
            ? `Fast script: ${item.preferred_script_lang}`
            : "",
        ]
          .filter(Boolean)
          .map(esc)
          .join(" &middot; ")}</div>`
      : "";

  const links = [];
  if (item.skill_path) {
    links.push(
      `<a href="${REPO}/blob/main/${esc(item.skill_path)}">SKILL.md</a>`,
    );
    if (item.evidence) {
      links.push(
        `<a href="${REPO}/blob/main/${esc(item.evidence.distilled_result_path)}">Blind eval JSON</a>`,
      );
      links.push(
        `<a href="${REPO}/blob/main/${esc(item.evidence.cert_path)}">Cert JSON</a>`,
      );
    }
  } else if (item.external_repo) {
    links.push(`<a href="${esc(item.external_repo)}">Open sibling repo</a>`);
  } else {
    links.push(`<a href="${REPO}/blob/main/CONTRIBUTING.md">Fulfill via PR</a>`);
  }

  const cmd = item.p90_certified
    ? `PYTHONPATH=src python3 -m p90 eval ${item.fulfilled_by_skill} --mode both --split heldout --seeds 3`
    : `PYTHONPATH=src python3 -m p90 search "${item.id}"`;

  return `
    <details class="row">
      <summary>
        <div class="row-main">
          <div class="row-top">
            <span class="row-id">${esc(item.id)}</span>
            <span class="row-domain">${esc(item.domain)}</span>
          </div>
          <p class="row-title">${esc(item.title)}</p>
        </div>
        <span class="row-status ${statusCls}">${esc(statusLabel)}</span>
      </summary>
      <div class="row-body">
        <p>${esc(item.scope)}</p>
        ${metrics}
        <div class="row-actions">
          ${links.join("")}
          <button type="button" class="btn-copy" data-cmd="${esc(cmd)}">Copy CLI</button>
        </div>
      </div>
    </details>`;
}

function render() {
  if (!CATALOG) return;
  const q = document.getElementById("search").value;
  const items = CATALOG.skills
    .filter((it) => {
      if (statusFilter === "fulfilled" && !it.p90_certified) return false;
      if (
        statusFilter === "open" &&
        (it.p90_certified || it.status === "external")
      ) {
        return false;
      }
      if (domainFilter !== "all" && it.domain !== domainFilter) return false;
      return true;
    })
    .map((it) => ({ item: it, score: scoreTask(it, q) }))
    .filter((x) => !q.trim() || x.score > 0)
    .sort((a, b) => b.score - a.score)
    .map((x) => x.item);

  const countEl = document.getElementById("result-count");
  if (q.trim() || domainFilter !== "all" || statusFilter !== "all") {
    countEl.hidden = false;
    countEl.textContent =
      `${items.length.toLocaleString()} of ${CATALOG.stats.total_tasks.toLocaleString()} canonical tasks` +
      (q.trim() ? ` matching "${q.trim()}"` : "");
  } else {
    countEl.hidden = true;
  }

  const root = document.getElementById("list-root");
  if (!items.length) {
    root.innerHTML = `<p class="search-note">No tasks match "${esc(q.trim())}". Propose one in <code>registry/tasks.json</code>.</p>`;
    return;
  }

  const certified = items.filter((i) => i.p90_certified);
  const rest = items.filter((i) => !i.p90_certified);
  const shownRest = rest.slice(0, visibleLimit);
  const remaining = rest.length - shownRest.length;

  let html = "";
  if (certified.length) {
    html += `<section class="certified-section"><h2 class="group-head group-head-certified">P90 Certified Tasks (${certified.length.toLocaleString("en-US")})</h2><div class="list list-certified">${certified.map(renderRow).join("")}</div></section>`;
  }
  if (rest.length) {
    html += `<section class="registry-section"><h2 class="group-head group-head-registry">Task Registry &mdash; Awaiting Tests (${rest.length.toLocaleString("en-US")})</h2><div class="list list-registry">${shownRest.map(renderRow).join("")}</div>`;
    if (remaining > 0) {
      const nextStep = Math.min(PAGE_SIZE, remaining);
      html += `<div class="row-actions" style="margin-top:16px"><button type="button" class="btn-copy" id="btn-load-more">Show ${nextStep} more (${remaining.toLocaleString("en-US")} remaining)</button></div>`;
    }
    html += `</section>`;
  }
  root.innerHTML = html;

  const moreBtn = document.getElementById("btn-load-more");
  if (moreBtn) {
    moreBtn.addEventListener("click", () => {
      visibleLimit += PAGE_SIZE;
      render();
    });
  }

  root.querySelectorAll(".btn-copy").forEach((btn) => {
    if (btn.id === "btn-load-more") return;
    btn.addEventListener("click", async () => {
      await navigator.clipboard.writeText(btn.dataset.cmd);
      const orig = btn.textContent;
      btn.textContent = "Copied";
      setTimeout(() => {
        btn.textContent = orig;
      }, 1200);
    });
  });
}

function shortStudentName(model) {
  const raw = String(model || "").trim();
  if (!raw) return "LFM3-1.7B";
  const leaf = raw.split("/").pop() || raw;
  const cleaned = leaf
    .replace(/-gguf(?::.*)?$/i, "")
    .split(":")[0]
    .trim();
  return cleaned || "LFM3-1.7B";
}

function formatHeadline(s) {
  const fulfilled = Number(s.tasks_fulfilled ?? s.tasks_tested ?? 0);
  const certified = Number(s.certified_skills ?? 0);
  const total = Number(s.total_tasks ?? fulfilled);
  const tested = Number(s.tasks_tested ?? fulfilled);
  const planned = Number(s.tasks_planned ?? Math.max(0, total - tested));
  const taskWord = fulfilled === 1 ? "task" : "tasks";
  const skillWord = certified === 1 ? "skill" : "skills";
  const base = `P90 Certified: ${fulfilled.toLocaleString("en-US")} ${taskWord} (${certified.toLocaleString("en-US")} ${skillWord})`;
  return planned > 0
    ? `${base} · ${planned.toLocaleString("en-US")} awaiting tests`
    : base;
}

function formatHeadlineParts(s, referenceStudent) {
  const fulfilled = Number(s.tasks_fulfilled ?? s.tasks_tested ?? 0);
  const certified = Number(s.certified_skills ?? 0);
  const total = Number(s.total_tasks ?? fulfilled);
  const tested = Number(s.tasks_tested ?? fulfilled);
  const planned = Number(s.tasks_planned ?? Math.max(0, total - tested));
  const trials = Number(s.total_blind_trials ?? 0);
  const failures = Number(s.total_blind_failures ?? 0);

  const taskWord = fulfilled === 1 ? "task" : "tasks";
  const skillWord = certified === 1 ? "skill" : "skills";
  const trialWord = trials === 1 ? "trial" : "trials";
  const failWord = failures === 1 ? "failure" : "failures";
  const candidateWord = total === 1 ? "candidate" : "candidates";
  const student = shortStudentName(referenceStudent);

  return {
    primary: `P90 Certified: ${fulfilled.toLocaleString("en-US")} ${taskWord}`,
    secondary: `${certified.toLocaleString("en-US")} ${skillWord} · ${student} · ${failures.toLocaleString("en-US")} ${failWord} on sealed held-out`,
    trials: `${trials.toLocaleString("en-US")} blind ${trialWord} · ${failures.toLocaleString("en-US")} ${failWord}`,
    registry:
      planned > 0
        ? `Task registry: ${total.toLocaleString("en-US")} ${candidateWord}, ${planned.toLocaleString("en-US")} awaiting tests`
        : `Task registry: ${total.toLocaleString("en-US")} ${candidateWord}, all tested`,
    summary: formatHeadline(s),
  };
}

function getBuildId() {
  const script =
    document.currentScript || document.querySelector('script[src*="app.js"]');
  if (script) {
    const fromAttr = script.getAttribute("data-build-id");
    if (fromAttr) return fromAttr;
    try {
      const v = new URL(
        script.getAttribute("src") || script.src,
        window.location.href,
      ).searchParams.get("v");
      if (v) return v;
    } catch {
      // Ignore URL parse error and fall back to timestamp bucket.
    }
  }
  return String(Math.floor(Date.now() / 30000));
}

const BUILD_ID = getBuildId();
let currentBuildId = BUILD_ID;

function statusMinuteBucket(nowMs = Date.now()) {
  return Math.floor(nowMs / STATUS_POLL_MS);
}

function formatRelativeTime(isoUtc, nowMs = Date.now()) {
  if (!isoUtc) return "recently";
  const parsed = Date.parse(isoUtc);
  if (Number.isNaN(parsed)) {
    return `${String(isoUtc).replace("T", " ").slice(0, 16)} UTC`;
  }
  const diffSec = Math.floor((nowMs - parsed) / 1000);
  if (diffSec < 45) return "just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return `${Math.floor(diffSec / 86400)}d ago`;
}

function setTextIfPresent(id, text) {
  const el = document.getElementById(id);
  if (el) el.textContent = text;
}

function applyStats(s, generatedUtc, referenceStudent) {
  if (!s) return;
  const tested = Number(s.tasks_tested ?? s.tasks_fulfilled ?? 0);
  const total = Number(s.total_tasks ?? tested);
  const fulfilled = Number(s.tasks_fulfilled ?? tested);
  const certified = Number(s.certified_skills ?? 0);
  const trials = Number(s.total_blind_trials ?? 0);
  const failures = Number(s.total_blind_failures ?? 0);
  const pct = Math.max(2, Math.round((fulfilled / Math.max(1, total)) * 100));
  const parts = formatHeadlineParts(
    s,
    referenceStudent || CATALOG?.reference_student || lastStatus?.latest_results?.[0]?.model,
  );

  setTextIfPresent("st-primary", parts.primary);
  setTextIfPresent("st-secondary", parts.secondary);
  setTextIfPresent("st-trials", parts.trials);
  setTextIfPresent("st-registry", parts.registry);
  setTextIfPresent("st-summary", parts.summary);
  const bar = document.getElementById("st-bar");
  if (bar) bar.style.width = `${pct}%`;

  if (generatedUtc) {
    setTextIfPresent(
      "generated-at",
      `Auto-updated ${String(generatedUtc).replace("T", " ").slice(0, 16)} UTC`,
    );
  }

  // Guarded updates for PR #1 KPI cells so a rebased layout composes cleanly.
  setTextIfPresent(
    "kpi-fulfilled",
    `${fulfilled.toLocaleString("en-US")} / ${total.toLocaleString("en-US")}`,
  );
  if (s.coverage_pct != null) {
    setTextIfPresent(
      "kpi-fulfilled-sub",
      `Canonical tasks certified (${s.coverage_pct}%)`,
    );
  }
  setTextIfPresent(
    "kpi-skills",
    `${certified.toLocaleString("en-US")} ${certified === 1 ? "skill" : "skills"}`,
  );
  setTextIfPresent(
    "kpi-trials",
    `${trials.toLocaleString("en-US")} / ${trials.toLocaleString("en-US")}`,
  );
  setTextIfPresent("kpi-failures", String(failures));
  if (s.domains_count != null) {
    setTextIfPresent(
      "registry-scope-tag",
      `${total.toLocaleString("en-US")} tasks · ${Number(s.domains_count).toLocaleString("en-US")} domains (sharded registry)`,
    );
  }
}

function renderUpdatedLine(statusData) {
  const el = document.getElementById("live-updated");
  if (!el || !statusData) return;
  const rel = formatRelativeTime(statusData.generated_utc);
  const rawSha =
    typeof statusData.git_sha === "string" ? statusData.git_sha.trim() : "";
  const validSha = /^[0-9a-fA-F]{7,40}$/.test(rawSha) ? rawSha : "";

  el.dataset.buildId = statusData.build_id || "";
  el.dataset.gitSha = validSha;
  if (validSha) {
    const shortSha = validSha.slice(0, 7);
    el.innerHTML =
      `Updated ${esc(rel)} &middot; ` +
      `<a href="${REPO}/commit/${encodeURIComponent(validSha)}" title="${esc(validSha)}">${esc(shortSha)}</a>`;
  } else {
    el.textContent = `Updated ${rel}`;
  }
}

function applyStatus(statusData) {
  if (!statusData) return;
  lastStatus = statusData;
  const student =
    statusData.latest_results?.[0]?.model || CATALOG?.reference_student;
  applyStats(statusData.stats, statusData.generated_utc, student);
  renderUpdatedLine(statusData);
}

function applyCatalog(data) {
  const s = data.stats;
  const sig = `${data.build_id || ""}|${data.generated_utc}|${s.total_tasks}|${s.tasks_tested}|${s.tasks_planned}|${s.tasks_fulfilled}|${s.certified_skills}|${s.total_blind_trials}`;
  if (sig === lastCatalogSignature) return;
  lastCatalogSignature = sig;
  for (const item of data.skills || []) {
    item._idLower = String(item.id || "").toLowerCase();
    item._hay = buildSearchHaystack(item);
  }
  CATALOG = data;
  applyStats(s, CATALOG.generated_utc, CATALOG.reference_student);

  const sel = document.getElementById("domain-select");
  if (sel && CATALOG.domains) {
    const domains = Object.keys(CATALOG.domains).sort();
    if (domainFilter !== "all" && !CATALOG.domains[domainFilter]) {
      domainFilter = "all";
    }
    sel.innerHTML =
      `<option value="all">All ${domains.length} domains</option>` +
      domains
        .map(
          (d) =>
            `<option value="${esc(d)}">${esc(d)} (${CATALOG.domains[d].fulfilled}/${CATALOG.domains[d].total})</option>`,
        )
        .join("");
    sel.value = domainFilter;
  }
  render();
}

async function fetchStatusLive() {
  const res = await fetch(`./status.json?t=${statusMinuteBucket()}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function fetchCatalogLive(buildId = currentBuildId) {
  const query = `v=${encodeURIComponent(buildId || BUILD_ID)}`;
  const res = await fetch(`./catalog.json?${query}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function refreshStatus({ ignoreVisibility = false } = {}) {
  if (!ignoreVisibility && document.visibilityState === "hidden") {
    return { updated: false, buildId: currentBuildId };
  }
  const status = await fetchStatusLive();
  const nextBuildId = status.build_id || "";
  const buildChanged = Boolean(nextBuildId && nextBuildId !== currentBuildId);

  applyStatus(status);
  if (buildChanged) {
    currentBuildId = nextBuildId;
    const catalog = await fetchCatalogLive(nextBuildId);
    applyCatalog(catalog);
    applyStatus(status);
  }
  return { updated: buildChanged, buildId: currentBuildId, status };
}

window.__p90RefreshStatus = () => refreshStatus({ ignoreVisibility: true });

async function init() {
  const sel = document.getElementById("domain-select");
  sel.addEventListener("change", () => {
    domainFilter = sel.value;
    visibleLimit = PAGE_SIZE;
    render();
  });

  document.querySelectorAll("#status-pills button").forEach((btn) => {
    btn.addEventListener("click", () => {
      statusFilter = btn.dataset.filter;
      visibleLimit = PAGE_SIZE;
      document
        .querySelectorAll("#status-pills button")
        .forEach((b) => b.classList.toggle("active", b === btn));
      render();
    });
  });

  const searchEl = document.getElementById("search");
  let searchTimer = null;
  searchEl.addEventListener("input", () => {
    visibleLimit = PAGE_SIZE;
    window.clearTimeout(searchTimer);
    if (!searchEl.value.trim()) {
      render();
      return;
    }
    searchTimer = window.setTimeout(() => render(), 120);
  });
  const params = new URLSearchParams(window.location.search);
  if (params.get("q")) searchEl.value = params.get("q");

  let initialStatus = null;
  try {
    initialStatus = await fetchStatusLive();
    if (initialStatus.build_id) {
      currentBuildId = initialStatus.build_id;
    }
    applyStatus(initialStatus);
  } catch {
    // Fall back to direct catalog load if status.json is unavailable.
  }

  applyCatalog(await fetchCatalogLive(currentBuildId));
  if (initialStatus) {
    applyStatus(initialStatus);
  }

  // Poll compact status.json every 60s while visible; refetch catalog.json only when build_id changes.
  const pollQuietly = () => {
    if (document.visibilityState === "hidden") return;
    refreshStatus().catch(() => {});
  };
  window.setInterval(pollQuietly, STATUS_POLL_MS);
  document.addEventListener("visibilitychange", pollQuietly);
}

init().catch((err) => {
  document.getElementById("list-root").innerHTML =
    `<p class="search-note">Failed to load catalog: ${esc(err.message)}</p>`;
});
