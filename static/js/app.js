"use strict";
// Saathi Claim browser client: push-to-talk capture, WebSocket protocol, streamed PCM playback, live claim card.
(() => {
  const $ = (id) => document.getElementById(id);
  const S = {
    ws: null, ctx: null, node: null, stream: null, token: null, claimId: null,
    live: false, recording: false, toggled: false, pressedAt: 0, preroll: [], micOk: false,
    sources: [], nextTime: 0, sampleRate: 24000, lang: "auto", rec: null, langs: {},
    lastClaim: null,
  };
  const PREROLL_FRAMES = 8; // ~256 ms kept before the button press so the first syllable is not clipped

  // ------------------------------------------------------------------ UI helpers
  function addMsg(role, text, meta) {
    const d = document.createElement("div");
    d.className = `msg ${role}`;
    d.textContent = text;
    if (meta) {
      const m = document.createElement("span");
      m.className = "meta";
      m.textContent = meta;
      d.appendChild(m);
    }
    $("log").appendChild(d);
    $("log").scrollTop = $("log").scrollHeight;
  }
  function setMode(text, cls) { const m = $("mode"); m.textContent = text; m.className = `chip ${cls}`; }
  function setPtt(state) {
    const b = $("ptt");
    b.classList.toggle("recording", state === "rec");
    b.classList.toggle("thinking", state === "think");
    b.setAttribute("aria-label", state === "rec" ? "Recording, release to send" : "Hold to talk");
  }

  const FIELD_ROWS = [
    ["injury", "Anyone hurt"], ["policy", "Policy number"], ["vehicle", "Vehicle number"], ["datetime", "Date & time"],
    ["location", "Location"], ["parts", "Damaged parts"], ["third", "Other vehicle"],
  ];
  const STATE_TO_ROW = {
    injury_q: "injury", halted_injury: "injury", policy: "policy", policy_confirm: "policy", vehicle: "vehicle", vehicle_confirm: "vehicle",
    datetime: "datetime", datetime_time: "datetime", datetime_ampm: "datetime", location: "location", parts: "parts",
    third_party: "third", tp_vehicle: "third", tp_vehicle_confirm: "third",
  };

  function segsEl(segs) {
    const w = document.createElement("span");
    w.className = "segs";
    segs.forEach((s) => { const c = document.createElement("span"); c.className = "seg"; c.textContent = s; w.appendChild(c); });
    return w;
  }

  const STEPS = [["injury", "Safety"], ["policy", "Policy"], ["vehicle", "Vehicle"], ["datetime", "When"],
    ["location", "Where"], ["parts", "Damage"], ["third", "Other vehicle"]];

  function renderSteps(c) {
    const ol = $("steps");
    ol.textContent = "";
    const done = {
      injury: c.injury.anyone_hurt !== null && !c.injury.halted,
      policy: c.policy_number.confirmed, vehicle: c.vehicle_number.confirmed,
      datetime: !!c.incident_datetime.value, location: !!c.location.value,
      parts: !!(c.damaged_parts.value && c.damaged_parts.value.length),
      third: c.third_party.involved !== null && (c.status === "complete" || !["third_party", "tp_vehicle", "tp_vehicle_confirm"].includes(c.state)),
    };
    const now = c.status === "complete" ? null : STATE_TO_ROW[c.state];
    STEPS.forEach(([k, label]) => {
      const li = document.createElement("li");
      li.textContent = label;
      if (k === "injury" && c.injury.halted) li.className = "s-alert";
      else if (k === now) li.className = "s-now";
      else if (done[k]) li.className = "s-done";
      ol.appendChild(li);
    });
  }

  const T_LABEL = {
    heard: ["Heard", "k-ok"], heard_in_story: ["Picked up from your story", "k-ok"], repaired: ["Auto-repaired", "k-fix"],
    validated: ["Valid format", "k-ok"], unusual_format: ["Unusual format", "k-warn"], rejected: ["Didn't fit", "k-bad"],
    registry_match: ["Found in policy records", "k-ok"], registry_miss: ["Not in records (still accepted)", "k-warn"],
    registry_suggest: ["Sound-alike match suggested", "k-fix"], suggestion_rejected: ["You rejected the suggestion", "k-warn"],
    which_part: ["Asked which part was wrong", "k-warn"], correction: ["Your voice correction", "k-fix"],
    restart: ["Started this number again", "k-warn"], confirmed: ["Confirmed by you", "k-ok"],
  };
  const FIELD_NAME = { policy: "Policy number", vehicle: "Vehicle number", tp_vehicle: "Other vehicle number" };

  function chip(text, cls) { const c = document.createElement("span"); c.className = `mono-chip ${cls || ""}`; c.textContent = text; return c; }

  function renderTrace(trace) {
    const box = $("traceBox");
    const root = $("trace");
    if (!trace || !Object.keys(trace).length) { box.hidden = true; return; }
    box.hidden = false;
    root.textContent = "";
    Object.entries(trace).forEach(([field, steps]) => {
      const h = document.createElement("h3"); h.textContent = FIELD_NAME[field] || field; root.appendChild(h);
      const ul = document.createElement("ul"); ul.className = "tsteps";
      steps.forEach((e) => {
        const [label, cls] = T_LABEL[e.step] || [e.step, ""];
        const li = document.createElement("li"); li.className = cls;
        const b = document.createElement("b"); b.textContent = label + " "; li.appendChild(b);
        const arrow = () => { const a = document.createElement("span"); a.className = "arrow"; a.textContent = "→"; return a; };
        if (e.said) { const q = document.createElement("span"); q.className = "said"; q.textContent = `"${e.said}"`; li.appendChild(q); }
        if (e.step === "heard" || e.step === "heard_in_story") { if (e.chars) { if (e.said) li.appendChild(arrow()); li.appendChild(chip(e.chars)); } }
        else if (e.step === "repaired") { li.append(chip(e.before, "old"), arrow(), chip(e.after)); }
        else if (e.step === "registry_suggest") { li.append(chip(e.heard, "old"), arrow(), chip(e.suggestion)); }
        else if (e.step === "correction") { li.append(" ", chip(e.old, "old"), arrow(), chip(e.new)); }
        else if (e.value && e.step !== "suggestion_rejected") { li.append(chip(e.value)); }
        else if (e.chars) { li.append(chip(e.chars)); }
        if (e.reason) { const w = document.createElement("span"); w.className = "why"; w.textContent = e.reason; li.appendChild(w); }
        ul.appendChild(li);
      });
      root.appendChild(ul);
    });
  }

  function renderFields(c) {
    S.lastClaim = c;
    renderSteps(c);
    renderTrace(c.meta && c.meta.id_trace);
    const ol = $("fields");
    ol.textContent = "";
    $("claimRef").textContent = c.reference ? `#${c.reference}` : "";
    const pend = c.pending || {};
    const disp = c.display || {};
    for (const [key, label] of FIELD_ROWS) {
      const li = document.createElement("li");
      li.className = "field";
      const dot = document.createElement("span"); dot.className = "dot";
      const body = document.createElement("div");
      const lab = document.createElement("div"); lab.className = "label"; lab.textContent = label;
      const val = document.createElement("div"); val.className = "value";
      body.append(lab, val);
      li.append(dot, body);
      let status = "";
      if (key === "injury") {
        const h = c.injury.anyone_hurt;
        if (h === true) { val.textContent = c.injury.halted ? "Yes · claim paused · call 112" : "Yes · caller confirmed safe"; status = "alert"; }
        else if (h === false) { val.textContent = "No one hurt"; status = "confirmed"; }
      } else if (key === "policy" || key === "vehicle") {
        const f = key === "policy" ? c.policy_number : c.vehicle_number;
        if (f.confirmed) { val.appendChild(segsEl(disp[key])); status = "confirmed"; }
        else if (pend.field === key) {
          val.appendChild(segsEl(disp.pending));
          const t = document.createElement("span"); t.className = "tag"; t.textContent = pend.suggested ? "suggested · confirming" : "confirming";
          val.appendChild(t); status = "heard";
        }
      } else if (key === "datetime") {
        if (c.incident_datetime.value) { val.textContent = c.meta.incident_datetime_display || c.incident_datetime.value; status = c.incident_datetime.confirmed ? "confirmed" : "heard"; }
      } else if (key === "location") {
        if (c.location.value) { val.textContent = c.location.value; status = c.location.confirmed ? "confirmed" : "heard"; }
      } else if (key === "parts") {
        if (c.damaged_parts.value && c.damaged_parts.value.length) { val.textContent = c.damaged_parts.value.join(", "); status = c.damaged_parts.confirmed ? "confirmed" : "heard"; }
      } else if (key === "third") {
        const tp = c.third_party;
        if (tp.involved === false) { val.textContent = "No"; status = c.status === "complete" ? "confirmed" : "heard"; }
        else if (tp.involved === true) {
          val.textContent = "Yes";
          if (tp.vehicle_number) { val.append(" "); val.appendChild(segsEl(disp.tp_vehicle)); }
          else if (pend.field === "tp_vehicle") { val.append(" "); val.appendChild(segsEl(disp.pending)); }
          status = c.status === "complete" ? "confirmed" : "heard";
        }
      }
      if (status) li.classList.add(status);
      if (STATE_TO_ROW[c.state] === key && c.status !== "complete") li.classList.add("active");
      ol.appendChild(li);
    }
  }

  // ------------------------------------------------------------------ playback (streamed PCM16)
  function stopPlayback() {
    S.sources.forEach((s) => { try { s.stop(); } catch (_) { /* already stopped */ } });
    S.sources = [];
    S.nextTime = 0;
    if (window.speechSynthesis) window.speechSynthesis.cancel();
  }
  function playChunk(buf) {
    if (!S.ctx) return;
    const pcm = new Int16Array(buf);
    if (!pcm.length) return;
    const f = new Float32Array(pcm.length);
    for (let i = 0; i < pcm.length; i++) f[i] = pcm[i] / 32768;
    const ab = S.ctx.createBuffer(1, f.length, S.sampleRate);
    ab.copyToChannel(f, 0);
    const src = S.ctx.createBufferSource();
    src.buffer = ab;
    src.connect(S.ctx.destination);
    const t = Math.max(S.ctx.currentTime + 0.03, S.nextTime);
    src.start(t);
    S.nextTime = t + ab.duration;
    S.sources.push(src);
    src.onended = () => { S.sources = S.sources.filter((x) => x !== src); };
  }
  const BCP = { hi: "hi-IN", en: "en-IN", kn: "kn-IN", ta: "ta-IN", te: "te-IN", ml: "ml-IN", mr: "mr-IN", bn: "bn-IN", gu: "gu-IN", pa: "pa-IN" };
  function speakBrowser(text, lang) {
    if (!window.speechSynthesis) return;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = BCP[lang] || "en-IN";
    const v = window.speechSynthesis.getVoices().find((x) => x.lang === u.lang);
    if (v) u.voice = v;
    u.rate = 1.0;
    window.speechSynthesis.speak(u);
  }

  // ------------------------------------------------------------------ capture
  async function initAudio() {
    S.ctx = new (window.AudioContext || window.webkitAudioContext)();
    // Never block start-up on resume(): some browsers keep the context suspended until a later gesture.
    // We resume again on every push-to-talk press (see startRec).
    await Promise.race([S.ctx.resume().catch(() => {}), new Promise((r) => setTimeout(r, 800))]);
    try {
      S.stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, noiseSuppression: true, echoCancellation: true, autoGainControl: true },
      });
      await S.ctx.audioWorklet.addModule("/static/js/pcm-worklet.js");
      const src = S.ctx.createMediaStreamSource(S.stream);
      S.node = new AudioWorkletNode(S.ctx, "pcm-capture");
      const mute = S.ctx.createGain();
      mute.gain.value = 0;
      src.connect(S.node).connect(mute).connect(S.ctx.destination);
      S.node.port.onmessage = (e) => {
        if (S.recording) {
          const pcm = new Int16Array(e.data);
          let sum = 0;
          for (let i = 0; i < pcm.length; i += 4) sum += pcm[i] * pcm[i];
          const rms = Math.sqrt(sum / (pcm.length / 4)) / 32768;
          $("level").style.transform = `scale(${1 + Math.min(0.45, rms * 6)})`;
        }
        if (S.recording && S.live && S.ws && S.ws.readyState === 1) S.ws.send(e.data);
        else { S.preroll.push(e.data); if (S.preroll.length > PREROLL_FRAMES) S.preroll.shift(); }
      };
      S.micOk = true;
    } catch (err) {
      S.micOk = false;
      addMsg("agent", "Microphone is not available. You can type your answers instead.");
      showTyping(true);
    }
  }

  function initBrowserStt() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return null;
    const r = new SR();
    r.interimResults = true;
    r.continuous = true;
    let finalText = "";
    r.onresult = (ev) => {
      let interim = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        if (ev.results[i].isFinal) finalText += ev.results[i][0].transcript + " ";
        else interim += ev.results[i][0].transcript;
      }
      $("partial").textContent = (finalText + interim).trim();
    };
    r.onend = () => {
      const t = finalText.trim() || $("partial").textContent.trim();
      finalText = "";
      $("partial").textContent = "";
      setPtt("");
      if (t) sendText(t);
      else addMsg("agent", "I couldn't hear anything. Please try again.");
    };
    r.onerror = () => {};
    return r;
  }

  function startRec() {
    if (S.recording || !S.ws || S.ws.readyState !== 1) return;
    if (S.ctx && S.ctx.state !== "running") S.ctx.resume().catch(() => {});
    stopPlayback();
    S.recording = true;
    setPtt("rec");
    $("partial").textContent = "";
    if (S.live) {
      if (!S.micOk) { S.recording = false; setPtt(""); showTyping(true); return; }
      S.ws.send(JSON.stringify({ type: "ptt_start" }));
      S.preroll.forEach((f) => S.ws.send(f));
      S.preroll = [];
    } else if (S.rec) {
      S.rec.lang = S.lang === "auto" ? "en-IN" : BCP[S.lang] || "en-IN";
      try { S.rec.start(); } catch (_) { /* already started */ }
    } else {
      S.recording = false; setPtt(""); showTyping(true);
    }
  }
  function stopRec() {
    if (!S.recording) return;
    $("level").style.transform = "scale(1)";
    S.recording = false;
    S.toggled = false;
    if (S.live) {
      S.ws.send(JSON.stringify({ type: "ptt_end" }));
      setPtt("think");
    } else if (S.rec) {
      try { S.rec.stop(); } catch (_) { /* ignore */ }
      setPtt("think");
    }
  }

  function sendText(text) {
    if (!S.ws || S.ws.readyState !== 1 || !text.trim()) return;
    stopPlayback();
    S.ws.send(JSON.stringify({ type: "text", text: text.slice(0, 500) }));
    setPtt("think");
  }
  function showTyping(on) {
    $("typeForm").hidden = !on;
    $("typeToggle").setAttribute("aria-pressed", on ? "true" : "false");
    if (on) $("typeInput").focus();
  }

  // ------------------------------------------------------------------ socket
  function onServer(ev) {
    if (typeof ev.data !== "string") { playChunk(ev.data); return; }
    let m;
    try { m = JSON.parse(ev.data); } catch (_) { return; }
    switch (m.type) {
      case "ready":
        S.live = !!m.live;
        S.claimId = m.claim_id;
        setMode(S.live ? "Live · Gnani voice" : "Demo mode · browser voice", S.live ? "chip-live" : "chip-warn");
        if (!S.live) { S.rec = initBrowserStt(); if (!S.rec) showTyping(true); }
        S.ws.send(JSON.stringify({ type: "hello", lang: S.lang }));
        break;
      case "agent":
        addMsg("agent", m.text);
        if (!S.live) speakBrowser(m.text, m.lang);
        setPtt("");
        break;
      case "user":
        $("partial").textContent = "";
        addMsg("user", m.text || "(nothing heard)", m.stt_ms ? `${m.stt_source} · ${m.stt_ms} ms` : "");
        break;
      case "stt_partial": $("partial").textContent = m.text; break;
      case "audio_start": S.sampleRate = m.sample_rate || 24000; break;
      case "stop_audio": stopPlayback(); break;
      case "claim": renderFields(m.claim); break;
      case "injury_alert":
        $("injury").hidden = false;
        if (navigator.vibrate) navigator.vibrate([300, 150, 300]);
        break;
      case "latency": $("latency").textContent = `${m.first_audio_ms} ms`; break;
      case "done":
        $("injury").hidden = true;
        $("done").hidden = false;
        $("ref").textContent = m.reference;
        sessionStorage.setItem(`cv_token_${m.claim_id}`, S.token);
        $("summaryLink").href = `/claim?id=${encodeURIComponent(m.claim_id)}`;
        break;
      case "error": addMsg("agent", m.message === "session_expired" ? "Session expired. Please start a new claim." : "Something went wrong."); break;
      default: break;
    }
    if (S.lastClaim && S.lastClaim.status !== "halted_injury" && m.type === "claim") $("injury").hidden = true;
  }

  async function connect() {
    const r = await fetch("/api/session", { method: "POST" });
    if (!r.ok) throw new Error("session");
    const j = await r.json();
    S.token = j.token;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    S.ws = new WebSocket(`${proto}://${location.host}/ws?token=${encodeURIComponent(S.token)}`);
    S.ws.binaryType = "arraybuffer";
    S.ws.onmessage = onServer;
    S.ws.onclose = () => { setMode("disconnected", "chip-muted"); setPtt(""); };
  }

  // ------------------------------------------------------------------ wiring
  async function loadLanguages() {
    try {
      const r = await fetch("/api/config");
      const j = await r.json();
      S.langs = j.languages || {};
      const sel = $("lang");
      Object.entries(S.langs).forEach(([code, name]) => {
        const o = document.createElement("option"); o.value = code; o.textContent = name; sel.appendChild(o);
      });
      setMode(j.live ? "Live · Gnani voice" : "Demo mode", j.live ? "chip-live" : "chip-warn");
    } catch (_) { /* offline */ }
  }

  $("startBtn").addEventListener("click", async () => {
    $("startBtn").disabled = true;
    try {
      await initAudio();
      await connect();
      $("start").hidden = true;
      $("app").hidden = false;
      $("controls").hidden = false;
    } catch (e) {
      $("startBtn").disabled = false;
      addMsg("agent", "Could not connect. Please check your network and try again.");
      $("start").hidden = true; $("app").hidden = false;
    }
  });

  const ptt = $("ptt");
  ptt.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    if (S.toggled) { stopRec(); return; }
    S.pressedAt = performance.now();
    startRec();
    try { ptt.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
  });
  const release = () => {
    if (!S.recording || S.toggled) return;
    if (performance.now() - S.pressedAt < 300) { S.toggled = true; return; } // quick tap -> toggle mode
    stopRec();
  };
  ptt.addEventListener("pointerup", release);
  ptt.addEventListener("pointercancel", release);
  ptt.addEventListener("contextmenu", (e) => e.preventDefault());

  document.addEventListener("keydown", (e) => {
    if (e.code !== "Space" || e.repeat || document.activeElement === $("typeInput") || $("app").hidden) return;
    e.preventDefault();
    startRec();
  });
  document.addEventListener("keyup", (e) => {
    if (e.code !== "Space" || document.activeElement === $("typeInput") || $("app").hidden) return;
    e.preventDefault();
    stopRec();
  });

  $("typeToggle").addEventListener("click", () => showTyping($("typeForm").hidden));
  $("typeForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const v = $("typeInput").value;
    $("typeInput").value = "";
    sendText(v);
  });
  $("lang").addEventListener("change", (e) => {
    S.lang = e.target.value;
    if (S.ws && S.ws.readyState === 1) S.ws.send(JSON.stringify({ type: "set_lang", lang: S.lang }));
  });
  $("newClaim").addEventListener("click", () => location.reload());
  if (window.speechSynthesis) window.speechSynthesis.getVoices();
  setInterval(() => {
    const talking = (S.ctx && S.nextTime > S.ctx.currentTime) || (window.speechSynthesis && window.speechSynthesis.speaking);
    $("speaking").hidden = !talking;
  }, 150);
  loadLanguages();
})();
