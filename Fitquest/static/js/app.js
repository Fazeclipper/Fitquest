const FQ = {};

// Read the CSRF token that base.html put in a <meta> tag.
FQ.csrf = () => document.querySelector('meta[name="csrf-token"]').content;

// Send JSON to the server. Returns the parsed JSON reply.
FQ.post = async (url, data) => {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRFToken": FQ.csrf() },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Server said " + res.status);
  return res.json();
};

// Show a toast message from JavaScript.
FQ.toast = (msg, type = "info") => {
  const box = document.querySelector(".toasts");
  const t = document.createElement("div");
  t.className = "toast " + type;
  t.innerHTML = "<span></span><button aria-label='Dismiss'>×</button>";
  t.querySelector("span").textContent = msg;      // textContent = safe, no HTML injection
  t.querySelector("button").onclick = () => t.remove();
  box.appendChild(t);
  setTimeout(() => t.remove(), 5000);
};

// Auto-hide flash messages.
document.querySelectorAll(".toast").forEach(t => setTimeout(() => t.remove(), 5000));

// Tabs (used on the client detail page).
document.querySelectorAll(".tabs").forEach(tabs => {
  tabs.addEventListener("click", e => {
    const btn = e.target.closest(".tab[data-tab]");
    if (!btn) return;
    tabs.querySelectorAll(".tab").forEach(t => t.classList.toggle("active", t === btn));
    document.querySelectorAll(".tab-panel").forEach(p => p.classList.toggle("active", p.id === btn.dataset.tab));
    history.replaceState(null, "", "#" + btn.dataset.tab);
    window.dispatchEvent(new Event("resize"));   // lets charts resize inside newly shown tabs
  });
  // Open the tab named in the URL (#progress etc.)
  const want = location.hash.slice(1);
  const btn = want && tabs.querySelector(`.tab[data-tab="${CSS.escape(want)}"]`);
  if (btn) btn.click();
});

// Confetti: lots of small coloured rectangles falling with gravity on a <canvas>.
FQ.confetti = (duration = 2500) => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const c = document.createElement("canvas");
  c.id = "confetti";
  document.body.appendChild(c);
  const ctx = c.getContext("2d");
  const resize = () => { c.width = innerWidth; c.height = innerHeight; };
  resize();
  const colors = ["#c8ff4d", "#8b5cf6", "#22d3ee", "#f472b6", "#ff9f43"];
  const pieces = Array.from({ length: 180 }, () => ({
    x: Math.random() * c.width, y: -20 - Math.random() * c.height * 0.5,
    w: 6 + Math.random() * 6, h: 10 + Math.random() * 8,
    vx: -2 + Math.random() * 4, vy: 2 + Math.random() * 4,
    r: Math.random() * Math.PI, vr: -0.2 + Math.random() * 0.4,
    color: colors[Math.floor(Math.random() * colors.length)],
  }));
  const end = performance.now() + duration;
  (function frame(now) {
    ctx.clearRect(0, 0, c.width, c.height);
    pieces.forEach(p => {
      p.x += p.vx; p.y += p.vy; p.vy += 0.05; p.r += p.vr;
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.r);
      ctx.fillStyle = p.color; ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h); ctx.restore();
    });
    if (now < end) requestAnimationFrame(frame); else c.remove();
  })(performance.now());
};
