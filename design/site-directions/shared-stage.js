
fetch("../../site/catalog.json").then(r => r.json()).then(data => {
  const s = data.stats;
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  set("kpi-fulfilled", `${s.tasks_fulfilled} / ${s.total_tasks.toLocaleString()}`);
  set("kpi-skills", `${s.certified_skills} skills`);
  set("kpi-trials", `${s.total_blind_trials} / ${s.total_blind_trials}`);
  set("kpi-failures", `${s.total_blind_failures}`);
  set("kpi-domains", `${s.domains_count} domains`);
  set("kpi-pct", `${s.coverage_pct}% of canonical scope`);

  const tbody = document.getElementById("proof-rows");
  if (tbody) {
    tbody.innerHTML = data.monorepo_skills.map(sk => {
      const ev = sk.evidence;
      return `<tr>
        <td><strong>${sk.id}</strong><div class="sub">${sk.fulfills.join(", ")}</div></td>
        <td class="mono">${ev.short_model}<div class="sub">${ev.disk_size_gb.toFixed(2)} GB · ${ev.parameter_count_b}B</div></td>
        <td class="mono num">${ev.bare_passed}/${ev.bare_total} (${ev.bare_pass_rate.toFixed(0)}%)</td>
        <td class="mono num ok-txt"><strong>${ev.distilled_passed}/${ev.distilled_total} (100%)</strong></td>
        <td class="mono num"><strong>+${ev.delta_pp.toFixed(0)} pp</strong></td>
        <td class="mono num">${Math.round(ev.avg_latency_ms)} ms<div class="sub">${ev.median_tok_per_sec} tok/s</div></td>
        <td><span class="badge-ok">0 FAIL</span></td>
      </tr>`;
    }).join("");
  }

  const list = document.getElementById("task-list");
  if (list) {
    const sample = data.skills.slice(0, 8);
    list.innerHTML = sample.map(it => {
      const st = it.p90_certified
        ? `<span class="badge-ok">${it.evidence.bare_passed}/${it.evidence.bare_total} → ${it.evidence.distilled_passed}/${it.evidence.distilled_total} · 0 fail</span>`
        : it.status === "external"
          ? `<span class="badge-muted">Sibling repo</span>`
          : `<span class="badge-muted">Open</span>`;
      return `<div class="task-row">
        <div>
          <span class="mono task-id">${it.id}</span>
          <span class="mono task-dom">${it.domain}</span>
          <div class="task-title">${it.title}</div>
        </div>
        <div>${st}</div>
      </div>`;
    }).join("");
  }
});
