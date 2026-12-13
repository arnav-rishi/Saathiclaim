"use strict";
(async () => {
  const $ = (id) => document.getElementById(id);
  $("print").addEventListener("click", () => window.print());
  const id = new URLSearchParams(location.search).get("id") || "";
  const token = sessionStorage.getItem(`cv_token_${id}`);
  if (!id || !token) { $("status").textContent = "This summary is only available in the browser tab that filed the claim."; return; }
  const r = await fetch(`/api/claims/${encodeURIComponent(id)}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!r.ok) { $("status").textContent = r.status === 403 ? "Link expired. Summaries are available for 20 minutes." : "Claim not found."; return; }
  const c = await r.json();
  $("ref").textContent = `#${c.claim_id.split("-")[0].toUpperCase()}`;
  const badge = (txt, cls) => { const b = document.createElement("span"); b.className = `badge ${cls}`; b.textContent = txt; return b; };
  $("status").appendChild(badge(c.status.replace("_", " "), c.status === "complete" ? "ok" : c.status === "halted_injury" ? "danger" : "warn"));
  const rows = [
    ["Language", c.language],
    ["Policy number", c.policy_number.value, c.policy_number.confirmed, c.meta.policy_registry_match],
    ["Vehicle number", c.vehicle_number.value, c.vehicle_number.confirmed, c.meta.vehicle_registry_match],
    ["Date & time (IST)", c.meta.incident_datetime_display || c.incident_datetime.value, c.incident_datetime.confirmed],
    ["Location", c.location.value, c.location.confirmed],
    ["Damaged parts", (c.damaged_parts.value || []).join(", "), c.damaged_parts.confirmed],
    ["Other vehicle involved", c.third_party.involved === null ? "" : c.third_party.involved ? `Yes ${c.third_party.vehicle_number || "(number not known)"}` : "No"],
    ["Anyone hurt", c.injury.anyone_hurt === null ? "" : c.injury.anyone_hurt ? `Yes (112 advised; detected by ${c.injury.detected_by || "caller"})` : "No"],
  ];
  const tbl = $("table");
  rows.forEach(([k, v, conf, reg]) => {
    const tr = document.createElement("tr");
    const th = document.createElement("th"); th.textContent = k;
    const td = document.createElement("td"); td.textContent = v || "—";
    if (conf === true) { td.append(" "); td.appendChild(badge("confirmed by caller", "ok")); }
    if (reg) { td.append(" "); td.appendChild(badge(reg === "exact" ? "in registry" : "not in registry", reg === "exact" ? "ok" : "warn")); }
    tr.append(th, td);
    tbl.appendChild(tr);
  });
  (c.transcript || []).forEach((t) => {
    const d = document.createElement("div");
    d.className = `msg ${t.role === "agent" ? "agent" : "user"}`;
    d.textContent = t.text;
    $("transcript").appendChild(d);
  });
  $("json").textContent = JSON.stringify(c, null, 2);
})();
