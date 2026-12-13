"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const badge = (text, cls) => el("span", `badge ${cls}`, text);
  let token = sessionStorage.getItem("cv_admin") || "";
  $("token").value = token;

  async function load() {
    $("msg").textContent = "Loading…";
    const r = await fetch("/api/admin/claims", { headers: { "X-Admin-Token": token } });
    if (!r.ok) { $("msg").textContent = r.status === 403 ? "Wrong admin token (set ADMIN_TOKEN in .env)." : "Could not load claims."; return; }
    sessionStorage.setItem("cv_admin", token);
    const rows = await r.json();
    $("msg").textContent = rows.length ? "" : "No claims yet. File one from the main page.";
    renderStats(rows);
    renderTable(rows);
  }

  function renderStats(rows) {
    const s = $("stats");
    s.textContent = "";
    const n = rows.length;
    const done = rows.filter((r) => r.status === "complete").length;
    const injured = rows.filter((r) => r.injury && r.injury.anyone_hurt).length;
    const ids = rows.filter((r) => r.policy_confirmed && r.vehicle_confirmed).length;
    const corr = rows.reduce((a, r) => a + (r.corrections || 0), 0);
    [[n, "claims"], [done, "completed"], [injured, "injury flagged (112 advised)"], [ids, "IDs confirmed by caller"], [corr, "voice corrections applied"]]
      .forEach(([v, l]) => { const d = el("div", "stat"); d.append(el("b", null, String(v)), el("span", null, l)); s.appendChild(d); });
    s.hidden = false;
  }

  function idCell(value, confirmed, reg) {
    const td = el("td");
    if (!value) { td.textContent = "—"; return td; }
    td.append(el("span", "mono-chip", value), " ");
    if (confirmed) td.append(badge("confirmed", "ok"), " ");
    if (reg) td.append(badge(reg === "exact" ? "in records" : "not in records", reg === "exact" ? "ok" : "warn"));
    return td;
  }

  function renderTable(rows) {
    const tb = $("rows");
    tb.textContent = "";
    rows.forEach((r) => {
      const tr = el("tr", "row");
      tr.appendChild(el("td", "mono", r.reference));
      const st = el("td");
      st.appendChild(badge(r.status.replace("_", " "), r.status === "complete" ? "ok" : r.status === "halted_injury" ? "danger" : "warn"));
      tr.appendChild(st);
      tr.appendChild(el("td", null, r.language));
      tr.appendChild(idCell(r.policy, r.policy_confirmed, r.policy_registry));
      tr.appendChild(idCell(r.vehicle, r.vehicle_confirmed, r.vehicle_registry));
      tr.appendChild(el("td", null, r.when || "—"));
      tr.appendChild(el("td", null, r.location || "—"));
      tr.appendChild(el("td", null, (r.parts || []).join(", ") || "—"));
      const tp = r.third_party || {};
      tr.appendChild(el("td", null, tp.involved === null ? "—" : tp.involved ? `Yes ${tp.vehicle_number || ""}` : "No"));
      const chk = el("td");
      if (r.injury && r.injury.anyone_hurt) chk.append(badge("injury", "danger"), " ");
      if (r.corrections) chk.append(badge(`${r.corrections} correction${r.corrections > 1 ? "s" : ""}`, "warn"), " ");
      if (r.guardrail_rewrites) chk.append(badge(`${r.guardrail_rewrites} guardrail`, "warn"));
      tr.appendChild(chk);
      tr.addEventListener("click", () => openClaim(r.claim_id));
      tb.appendChild(tr);
    });
    $("tbl").hidden = !rows.length;
  }

  async function openClaim(id) {
    const r = await fetch(`/api/claims/${encodeURIComponent(id)}`, { headers: { "X-Admin-Token": token } });
    if (!r.ok) return;
    const c = await r.json();
    const d = $("drawer");
    d.textContent = "";
    d.appendChild(el("h2", null, `Claim #${c.claim_id.split("-")[0].toUpperCase()} · transcript`));
    const log = el("div", "log");
    (c.transcript || []).forEach((t) => log.appendChild(el("div", `msg ${t.role === "agent" ? "agent" : "user"}`, t.text)));
    d.appendChild(log);
    const trace = (c.meta && c.meta.id_trace) || {};
    Object.entries(trace).forEach(([f, steps]) => {
      d.appendChild(el("h3", null, `${f} trace`));
      const ul = el("ul", "tsteps");
      steps.forEach((e) => ul.appendChild(el("li", null, `${e.step}${e.said ? ` · "${e.said}"` : ""}${e.value ? ` · ${e.value}` : ""}${e.old ? ` · ${e.old} → ${e.new}` : ""}`)));
      d.appendChild(ul);
    });
    const pre = el("pre", null, JSON.stringify(c, null, 2));
    d.appendChild(pre);
    d.hidden = false;
    d.scrollIntoView({ behavior: "smooth" });
  }

  $("login").addEventListener("submit", (e) => { e.preventDefault(); token = $("token").value.trim(); load(); });
  if (token) load();
})();
