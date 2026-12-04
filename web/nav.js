// Shared by both pages: top bar with a pending-approval badge, and plain-language errors.
(function () {
  const A = window.API_BASE, T = window.ACCESS_TOKEN || "";
  window.explain = e => {
    if (e && e.reason) return e.reason;
    if (e && e.error === "not found") return "The server does not know this request. An old copy is probably still running. Stop it, then run npm run dev again.";
    if (e && e.error) return e.error;
    return `Cannot reach the API at ${A}. Start it with npm run dev, then reload.`;
  };
  const page = location.pathname.endsWith("approve.html") ? "approve" : "index";
  const nav = document.createElement("nav");
  nav.className = "top";
  nav.innerHTML = `<span class="brand">Invoice check <i></i></span>
    <a href="index.html" ${page === "index" ? 'aria-current="page"' : ""}>Analysis</a>
    <a href="approve.html" ${page === "approve" ? 'aria-current="page"' : ""}>Approval <span class="cnt" id="cnt" hidden></span></a>`;
  document.body.prepend(nav);
  window.setBrand = n => { const i = nav.querySelector(".brand i"); if (i) i.textContent = n; };
  async function tick() {
    try {
      const r = await fetch(A + "/api/drafts", { headers: { "X-Access-Token": T } });
      const l = await r.json();
      const n = Array.isArray(l) ? l.filter(d => d.status !== "sent").length : 0;
      const c = document.getElementById("cnt");
      c.hidden = !n; c.textContent = n ? n + " waiting" : "";
    } catch (e) {}
  }
  tick(); setInterval(tick, 2000);
})();
