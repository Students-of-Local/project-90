const REPO = "https://github.com/Students-of-Local/project-90";
const THEME_KEY = "p90-theme";
let CATALOG = null;
let statusFilter = "all";
let domainFilter = "all";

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
    btn.textContent = isDark ? "Light" : "Dark";
    btn.setAttribute("aria-pressed", String(isDark));
    btn.setAttribute(
      "aria-label",
      isDark ? "Switch to light mode" : "Switch to dark mode",
    );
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

function scoreTask(item, query) {
  const q = query.trim().toLowerCase();
  if (!q) return item.p90_certified ? 10 : item.status === "external" ? 3 : 1;
  const hay = [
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
  const tokens = q.split(/[^a-z0-9]+/).filter((t) => t.length >= 2);
  let s = 0;
  if (item.id.toLowerCase() === q) s += 100;
  else if (item.id.toLowerCase().includes(q)) s += 40;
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
      : "Open";
  const statusCls = item.p90_certified ? "ok" : "open";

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
      `${items.length} of ${CATALOG.stats.total_tasks} canonical tasks` +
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
  let html = "";
  if (certified.length) {
    html += `<h2 class="group-head">P90 Certified (${certified.length})</h2><div class="list">${certified.map(renderRow).join("")}</div>`;
  }
  if (rest.length) {
    html += `<h2 class="group-head">Open &amp; Planned (${rest.length})</h2><div class="list">${rest.map(renderRow).join("")}</div>`;
  }
  root.innerHTML = html;

  root.querySelectorAll(".btn-copy").forEach((btn) => {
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

async function init() {
  const res = await fetch("./catalog.json");
  CATALOG = await res.json();
  const s = CATALOG.stats;
  const pct = Math.max(
    2,
    Math.round((s.tasks_fulfilled / Math.max(1, s.total_tasks)) * 100),
  );
  document.getElementById("st-summary").textContent =
    `${s.tasks_fulfilled} of ${s.total_tasks} tasks certified (${s.certified_skills} skills)`;
  document.getElementById("st-trials").textContent =
    `${s.total_blind_trials} blind trials · ${s.total_blind_failures} failures`;
  const bar = document.getElementById("st-bar");
  if (bar) bar.style.width = `${pct}%`;
  document.getElementById("generated-at").textContent =
    `Auto-updated ${CATALOG.generated_utc.slice(0, 10)}`;

  const sel = document.getElementById("domain-select");
  const domains = Object.keys(CATALOG.domains).sort();
  sel.innerHTML =
    `<option value="all">All ${domains.length} domains</option>` +
    domains
      .map(
        (d) =>
          `<option value="${esc(d)}">${esc(d)} (${CATALOG.domains[d].fulfilled}/${CATALOG.domains[d].total})</option>`,
      )
      .join("");
  sel.addEventListener("change", () => {
    domainFilter = sel.value;
    render();
  });

  document.querySelectorAll("#status-pills button").forEach((btn) => {
    btn.addEventListener("click", () => {
      statusFilter = btn.dataset.filter;
      document
        .querySelectorAll("#status-pills button")
        .forEach((b) => b.classList.toggle("active", b === btn));
      render();
    });
  });

  const searchEl = document.getElementById("search");
  searchEl.addEventListener("input", render);
  const params = new URLSearchParams(window.location.search);
  if (params.get("q")) searchEl.value = params.get("q");
  render();
}

init().catch((err) => {
  document.getElementById("list-root").innerHTML =
    `<p class="search-note">Failed to load catalog: ${esc(err.message)}</p>`;
});
