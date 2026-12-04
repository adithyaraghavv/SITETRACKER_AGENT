// Shared by both pages: the app bar (invoice, progress steps, page tabs with a waiting count),
// small helpers, pop-up notices and plain-language errors. Load it before the page's own script.
(function () {
  const A = window.API_BASE, T = window.ACCESS_TOKEN || "";
  window.$ = id => document.getElementById(id);
  window.M = n => "$" + Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  window.Q = n => Number(n).toLocaleString("en-US", { maximumFractionDigits: 2 });
  window.esc = t => String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  window.api = async (p, b) => {
    const r = await fetch(A + p, { method: b ? "POST" : "GET", headers: { "Content-Type": "application/json", "X-Access-Token": T }, body: b ? JSON.stringify(b) : undefined });
    const j = await r.json(); if (!r.ok) throw j; return j;
  };
  window.calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  window.wait = ms => new Promise(res => setTimeout(res, calm ? 0 : ms));
  window.clock = t => new Date(t * 1000).toTimeString().slice(0, 5);   // log times are Unix seconds
  window.explain = e => {
    if (e && e.reason) return e.reason;
    if (e && e.error === "not found") return "The server does not know this request. An old copy is probably still running. Stop it, then run npm run dev again.";
    if (e && e.error) return e.error;
    return `Cannot reach the API at ${A}. Start it with npm run dev, then reload.`;
  };
  // Was this draft approved, then edited? Worked out from the server's own log, so both pages agree.
  window.voidOf = (d, log) => {
    if (!d || d.status !== "pending") return null;
    const mine = log.filter(x => x.draft === d.draft_id);
    const ai = mine.map(x => x.event).lastIndexOf("approved");
    if (ai < 0) return null;
    const ed = mine.slice(ai + 1).find(x => x.event === "edited_approval_cleared");
    return ed ? { old: mine[ai].hash, at: clock(ed.t) } : null;
  };
  window.voidHtml = v => `<div class="stamp void"><svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true"><circle cx="15" cy="15" r="13" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 10l10 10M20 10L10 20" stroke="currentColor" stroke-width="2.4"/></svg><b>Approval void</b><span>Approved as <span class="mono">${esc(v.old)}</span>, then the text changed at ${v.at}. The new version needs its own approval.</span></div>`;
  window.logHtml = (log, n) => log.slice(-n).reverse().map(x => `<li><span class="num">${clock(x.t)}</span><span>${esc(EVENTS[x.event] || x.event)}${x.reason ? " · " + esc(x.reason) : ""}</span><span class="mono">${esc(x.hash || "")}</span></li>`).join("");
  window.EVENTS ={ drafted: "Draft written", approved: "Approved", sent: "Sent", edited_approval_cleared: "Edited · approval void", rejected: "Rejected · nothing sent", blocked: "Blocked" };

  const page = location.pathname.endsWith("approve.html") ? "approve" : "index";
  const bar = document.createElement("header");
  bar.className = "app";
  bar.innerHTML = `<div class="in">
    <a class="brand" href="index.html"><svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><rect x="1" y="4" width="5" height="14" fill="#dfe4e8"/><rect x="7" y="4" width="8" height="14" fill="#f25c05"/><rect x="16" y="4" width="2.5" height="14" fill="#e3b505"/><rect x="19.5" y="4" width="1.5" height="14" fill="#2f6db5"/></svg><span>Invoice Check</span></a>
    <div class="inv" id="inv"></div>
    <ol class="steps" id="steps" aria-label="Progress"></ol>
    <nav class="tabs" aria-label="Pages"><a href="index.html" ${page === "index" ? 'aria-current="page"' : ""}>Analysis</a><a href="approve.html" ${page === "approve" ? 'aria-current="page"' : ""}>Approval<b id="cnt" hidden></b></a></nav></div>`;
  document.body.prepend(bar);
  const toastEl = document.createElement("div");
  toastEl.className = "toast"; toastEl.setAttribute("role", "status");
  document.body.append(toastEl);
  window.toast = m => { toastEl.textContent = m; toastEl.classList.add("on"); clearTimeout(window.toast.t); window.toast.t = setTimeout(() => toastEl.classList.remove("on"), 2600); };

  window.setBrand = (no, vendor, po) => {
    $("inv").textContent = [no, vendor, po].filter(Boolean).join(" · ");
    document.title = `${page === "approve" ? "Approval" : "Invoice check"}: ${no || "invoice"}`;
  };
  function steps(d) {
    const st = d ? d.status : "none";
    const s = [["Analysed", true], ["Draft written", !!d], ["Approved", st === "approved" || st === "sent"], ["Sent", st === "sent"]];
    const cur = s.findIndex(x => !x[1]);
    $("steps").innerHTML = s.map(([t, ok], i) => `<li class="${ok ? "done" : i === cur ? "now" : ""}"><i>${ok ? "✓" : i + 1}</i>${t}</li>`).join("");
  }
  async function tick() {
    try {
      const l = await api("/api/drafts");
      const n = l.filter(d => d.status !== "sent").length;
      $("cnt").hidden = !n; $("cnt").textContent = n || "";
      steps(l.length ? l[l.length - 1] : null);
    } catch (e) { steps(null); }
  }
  steps(null); tick(); setInterval(tick, 2000);
  window.navRefresh = tick;
})();
