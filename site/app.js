const REPO = "https://github.com/Students-of-Local/project-90";
const PAGE_SIZE = 100;
let CATALOG = null;
let lastSignature = "";
let statusFilter = "all";
let domainFilter = "all";
let visibleLimit = PAGE_SIZE;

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

function bindCopyButtons(container) {
  container.querySelectorAll(".btn-copy[data-cmd]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.cmd);
        const orig = btn.textContent;
        btn.textContent = "Copied";
        window.setTimeout(() => {
          btn.textContent = orig;
        }, 1200);
      } catch {
        // Clipboard unavailable in restricted contexts
      }
    });
  });
}

function renderProofTable(data) {
  const tbody = document.getElementById("proof-body");
  if (!tbody) return;
  const skills = (data.monorepo_skills || []).filter((sk) => sk.evidence);
  if (!skills.length) {
    tbody.innerHTML =
      '<tr><td colspan="7">No held-out benchmark evidence recorded yet.</td></tr>';
    return;
  }

  tbody.innerHTML = skills
    .map((sk) => {
      const ev = sk.evidence;
      const barePct = Math.max(0, Math.min(100, Number(ev.bare_pass_rate || 0)));
      const distPct = Math.max(
        0,
        Math.min(100, Number(ev.distilled_pass_rate || 0)),
      );
      const fulfills = (sk.fulfills || [sk.id]).join(", ");
      const cmd = `PYTHONPATH=src python3 -m p90 eval ${sk.id} --mode both --split heldout --seeds 3`;
      return `<tr>
        <td>
          <strong class="mono">${esc(sk.id)}</strong>
          <span class="cell-sub">Fulfills: <code>${esc(fulfills)}</code> · ${sk.skill_lines} lines</span>
          <div class="proof-links">
            <a href="${REPO}/blob/main/${esc(sk.skill_path)}">SKILL.md</a>
            <a href="${REPO}/blob/main/${esc(ev.bare_result_path)}">Bare JSON</a>
            <a href="${REPO}/blob/main/${esc(ev.distilled_result_path)}">Distilled JSON</a>
            <a href="${REPO}/blob/main/${esc(ev.cert_path)}">Cert JSON</a>
          </div>
        </td>
        <td class="mono">
          ${esc(ev.short_model)}
          <span class="cell-sub">${Number(ev.disk_size_gb).toFixed(2)} GB · ${ev.parameter_count_b}B</span>
        </td>
        <td class="mono num">
          ${ev.bare_passed}/${ev.bare_total}
          <span class="cell-sub">${barePct.toFixed(1)}%</span>
        </td>
        <td class="mono num ok-txt">
          <strong>${ev.distilled_passed}/${ev.distilled_total}</strong>
          <span class="cell-sub ok-txt">${distPct.toFixed(1)}%</span>
        </td>
        <td class="mono num">
          <strong>+${Number(ev.delta_pp).toFixed(1)} pp</strong>
          <div class="delta-bars" aria-hidden="true">
            <div class="bar-track"><div class="bar-fill-bare" style="width:${Math.max(barePct, 2)}%"></div></div>
            <div class="bar-track"><div class="bar-fill-dist" style="width:${distPct}%"></div></div>
          </div>
        </td>
        <td class="mono num">
          ${Math.round(ev.avg_latency_ms).toLocaleString()} ms
          <span class="cell-sub">${Number(ev.median_tok_per_sec).toFixed(1)} tok/s · ${Number(ev.avg_attempts).toFixed(2)}x</span>
        </td>
        <td>
          <span class="badge-ok">${sk.p90_certified ? "0 FAIL · CERTIFIED" : "DRAFT"}</span>
          <div class="proof-links">
            <button type="button" class="btn-copy" data-cmd="${esc(cmd)}">Copy eval</button>
          </div>
        </td>
      </tr>`;
    })
    .join("");

  bindCopyButtons(tbody);
}

function renderRow(item) {
  const statusLabel = item.p90_certified
    ? `${item.evidence.bare_passed}/${item.evidence.bare_total} → ${item.evidence.distilled_passed}/${item.evidence.distilled_total} · 0 fail`
    : item.status === "external"
      ? "Sibling repo"
      : "Open";
  const statusCls = item.p90_certified ? "badge-ok" : "badge-muted";

  const metrics = item.evidence
    ? `<div class="row-metrics">Skill: ${esc(item.fulfilled_by_skill)} &middot; ${esc(item.evidence.short_model)} (${Number(item.evidence.disk_size_gb).toFixed(2)} GB) &middot; ${Math.round(item.evidence.avg_latency_ms).toLocaleString()} ms &middot; AST + ClamAV scanned</div>`
    : item.lfm3_head || item.preferred_script_lang || item.checker
      ? `<div class="row-metrics">${[
          item.lfm3_head,
          item.preferred_script_lang
            ? `Fast script: ${item.preferred_script_lang}`
            : "",
          item.checker ? `Checker: ${item.checker}` : "",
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
      if (statusFilter === "external" && it.status !== "external") return false;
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
    html += `<h3 class="group-head">P90 Certified (${certified.length.toLocaleString()})</h3><div class="list">${certified.map(renderRow).join("")}</div>`;
  }
  if (rest.length) {
    html += `<h3 class="group-head">Open &amp; Sibling Scope (${rest.length.toLocaleString()})</h3><div class="list">${shownRest.map(renderRow).join("")}</div>`;
    if (remaining > 0) {
      const nextStep = Math.min(PAGE_SIZE, remaining);
      html += `<div class="row-actions" style="margin-top:16px"><button type="button" class="btn-copy" id="btn-load-more">Show ${nextStep} more (${remaining.toLocaleString()} remaining)</button></div>`;
    }
  }
  root.innerHTML = html;

  const moreBtn = document.getElementById("btn-load-more");
  if (moreBtn) {
    moreBtn.addEventListener("click", () => {
      visibleLimit += PAGE_SIZE;
      render();
    });
  }

  bindCopyButtons(root);
}

function applyCatalog(data) {
  const sig = `${data.generated_utc}|${data.stats.total_tasks}|${data.stats.tasks_fulfilled}|${data.stats.certified_skills}|${data.stats.total_blind_trials}`;
  if (sig === lastSignature) return;
  lastSignature = sig;
  CATALOG = data;
  const s = CATALOG.stats;

  const set = (id, text) => {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  };

  set("kpi-fulfilled", `${s.tasks_fulfilled.toLocaleString()} / ${s.total_tasks.toLocaleString()}`);
  set("kpi-fulfilled-sub", `Canonical tasks certified (${s.coverage_pct}%)`);
  set("kpi-skills", `${s.certified_skills} skills`);
  set("kpi-trials", `${s.total_blind_trials.toLocaleString()} / ${s.total_blind_trials.toLocaleString()}`);
  set("kpi-failures", String(s.total_blind_failures));
  set(
    "registry-scope-tag",
    `${s.total_tasks.toLocaleString()} tasks · ${s.domains_count} domains (sharded registry)`,
  );
  set(
    "generated-at",
    `Catalog synced ${CATALOG.generated_utc.replace("T", " ").slice(0, 16)} UTC`,
  );

  renderProofTable(CATALOG);

  const sel = document.getElementById("domain-select");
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
  render();
}

async function fetchCatalogLive() {
  const bucket = Math.floor(Date.now() / 30000);
  const res = await fetch(`./catalog.json?v=${bucket}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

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
      document.querySelectorAll("#status-pills button").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-pressed", String(active));
      });
      render();
    });
  });

  const searchEl = document.getElementById("search");
  searchEl.addEventListener("input", () => {
    visibleLimit = PAGE_SIZE;
    render();
  });
  const params = new URLSearchParams(window.location.search);
  if (params.get("q")) searchEl.value = params.get("q");

  applyCatalog(await fetchCatalogLive());

  const refreshQuietly = () => {
    if (document.visibilityState === "hidden") return;
    fetchCatalogLive().then(applyCatalog).catch(() => {});
  };
  window.setInterval(refreshQuietly, 60000);
  document.addEventListener("visibilitychange", refreshQuietly);
}

init().catch((err) => {
  const root = document.getElementById("list-root");
  if (root) {
    root.innerHTML = `<p class="search-note">Failed to load catalog: ${esc(err.message)}</p>`;
  }
});
