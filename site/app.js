const REPO = "https://github.com/Students-of-Local/project-90";
let CATALOG = null;
let statusFilter = "all";
let domainFilter = "all";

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

function scoreSkill(item, query) {
  const q = query.trim().toLowerCase();
  if (!q) return item.p90_certified ? 10 : item.status === "external" ? 3 : 1;
  const hay = [
    item.id,
    item.title,
    item.scope,
    item.domain,
    item.checker,
    item.fulfilled_by_skill || "",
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

function renderCard(item) {
  const badges = [];
  if (item.p90_certified) {
    badges.push('<span class="badge cert">P90 CERTIFIED</span>');
    badges.push('<span class="badge sec">SCANNED · MONOREPO</span>');
  } else if (item.status === "external") {
    badges.push('<span class="badge ext">SIBLING REPO</span>');
  } else {
    badges.push('<span class="badge open">OPEN TASK</span>');
  }

  let proofHtml = "";
  if (item.evidence) {
    const e = item.evidence;
    proofHtml = `
      <div class="proof">
        <div><span>Bare (${esc(e.short_model)})</span><strong>${e.bare_passed}/${e.bare_total} (${e.bare_pass_rate}%)</strong></div>
        <div><span>Distilled (Blind)</span><strong class="ok">${e.distilled_passed}/${e.distilled_total} (${e.distilled_failures} fail)</strong></div>
        <div><span>Fulfilled By Skill</span><strong class="gold">${esc(item.fulfilled_by_skill)}</strong></div>
        <div><span>Latency / Size</span><strong>${Math.round(e.avg_latency_ms)} ms &middot; ${e.disk_size_gb} GB</strong></div>
      </div>`;
  }

  const tags = (item.tags || [])
    .slice(0, 6)
    .map((t) => `<span class="tag">${esc(t)}</span>`)
    .join("");
  const links = [];
  if (item.skill_path) {
    links.push(`<a href="${REPO}/blob/main/${esc(item.skill_path)}">SKILL.md</a>`);
    if (item.evidence) {
      links.push(
        `<a href="${REPO}/blob/main/${esc(item.evidence.distilled_result_path)}">Evidence</a>`,
      );
      links.push(
        `<a href="${REPO}/blob/main/${esc(item.evidence.cert_path)}">Cert JSON</a>`,
      );
    }
  } else if (item.external_repo) {
    links.push(`<a href="${esc(item.external_repo)}">Open Sibling Repo</a>`);
  } else {
    links.push(`<a href="${REPO}/blob/main/CONTRIBUTING.md">Fulfill via PR</a>`);
  }

  const cmd = item.p90_certified
    ? `PYTHONPATH=src python3 -m p90 eval ${item.fulfilled_by_skill} --mode both --split heldout --seeds 3`
    : `PYTHONPATH=src python3 -m p90 search "${item.id}"`;

  return `
    <article class="card ${item.p90_certified ? "fulfilled" : ""}">
      <div class="card-head">
        <div class="card-id">${esc(item.id)}</div>
        <div class="badges">${badges.join("")}</div>
      </div>
      <h3 class="card-title">${esc(item.title)}</h3>
      <p class="card-scope">${esc(item.scope)}</p>
      ${proofHtml}
      <div class="tags"><span class="tag">${esc(item.domain)}</span>${item.lfm3_head ? `<span class="tag">${esc(item.lfm3_head)}</span>` : ""}${item.preferred_script_lang ? `<span class="tag">${esc(item.preferred_script_lang)}</span>` : ""}${tags}</div>
      <div class="card-foot">
        <div>${links.join(" &middot; ")}</div>
        <button type="button" class="btn-copy" data-cmd="${esc(cmd)}">Copy CLI</button>
      </div>
    </article>`;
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
    .map((it) => ({ item: it, score: scoreSkill(it, q) }))
    .filter((x) => !q.trim() || x.score > 0)
    .sort((a, b) => b.score - a.score);

  const grid = document.getElementById("grid");
  document.getElementById("result-count").textContent =
    `Showing ${items.length} of ${CATALOG.stats.total_tasks} canonical tasks` +
    (q.trim() ? ` matching "${q.trim()}"` : "");

  if (!items.length) {
    grid.innerHTML = `
      <div class="empty">
        <strong>No task matched "${esc(q.trim())}" under the current filter.</strong>
        <p>Propose it in <code>registry/tasks.json</code> and distill a ≤3B zero-failure skill via PR:</p>
        <code>PYTHONPATH=src python3 -m p90 scan --strict skills/&lt;task-id&gt;</code>
      </div>`;
    return;
  }

  grid.innerHTML = items.map((x) => renderCard(x.item)).join("");
  grid.querySelectorAll(".btn-copy").forEach((btn) => {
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

  document.getElementById("st-fulfilled").textContent =
    `${s.tasks_fulfilled} / ${s.total_tasks}`;
  document.getElementById("st-skills").textContent = s.certified_skills;
  document.getElementById("st-total").textContent = s.total_tasks;
  document.getElementById("st-trials").textContent =
    `${s.total_blind_trials} (${s.total_blind_failures} fail)`;
  document.getElementById("generated-at").textContent =
    `Catalog updated ${CATALOG.generated_utc}`;

  const domains = ["all", ...Object.keys(CATALOG.domains).sort()];
  const dp = document.getElementById("domain-pills");
  dp.innerHTML = domains
    .map((d) => {
      const label =
        d === "all"
          ? `all domains (${s.domains_count})`
          : `${d} (${CATALOG.domains[d].fulfilled}/${CATALOG.domains[d].total})`;
      return `<button type="button" class="pill ${d === "all" ? "active" : ""}" data-domain="${esc(d)}">${esc(label)}</button>`;
    })
    .join("");

  dp.querySelectorAll(".pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      domainFilter = btn.dataset.domain;
      dp.querySelectorAll(".pill").forEach((b) =>
        b.classList.toggle("active", b === btn),
      );
      render();
    });
  });

  document.querySelectorAll("#status-pills .pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      statusFilter = btn.dataset.filter;
      document
        .querySelectorAll("#status-pills .pill")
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
  document.getElementById("grid").innerHTML =
    `<div class="empty">Failed to load catalog.json: ${esc(err.message)}</div>`;
});
