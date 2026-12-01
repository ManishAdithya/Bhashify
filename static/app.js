// Bhashify website: shows whether the server is up and makes the "Copy" button work.
// Everything else on the page is static; the work happens in the Chrome extension.

async function checkStatus() {
  const status = document.getElementById("status");
  const text = document.getElementById("status-text");
  try {
    const res = await fetch("/api/health", { signal: AbortSignal.timeout(60000) });
    const h = await res.json();
    status.className = h.demo_mode ? "status demo" : "status live";
    text.textContent = h.demo_mode ? "demo mode" : "server online";
  } catch {
    status.className = "status off";
    text.textContent = "server offline";
  }
}

document.querySelectorAll(".copy").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const label = btn.querySelector(".copy-label");
    try {
      await navigator.clipboard.writeText(btn.dataset.copy);
      btn.classList.add("done");
      label.textContent = "Copied";
    } catch {
      label.textContent = "Select & copy";
    }
    setTimeout(() => { btn.classList.remove("done"); label.textContent = "Copy"; }, 1800);
  });
});

checkStatus();

// ------------------------------------------------------------ installable web app
// The service worker makes the site installable and lets it open offline (static/sw.js).
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => { /* still works as a website */ });
  });
}

const installBtn = document.getElementById("install-app");
const iosTip = document.getElementById("ios-tip");
const installed = () => window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
let deferredPrompt = null;

// Chrome, Edge, Samsung Internet, Android: the browser says when the app can be installed.
window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();              // show our own button instead of the browser's mini bar
  deferredPrompt = event;
  installBtn.hidden = false;
});

window.addEventListener("appinstalled", () => {
  deferredPrompt = null;
  installBtn.hidden = true;
});

// iPhone/iPad Safari has no install prompt: show how to add it to the home screen instead.
const isIos = /iphone|ipad|ipod/i.test(navigator.userAgent)
  || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
if (isIos && !installed()) installBtn.hidden = false;

installBtn.addEventListener("click", async () => {
  if (deferredPrompt) {
    deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    deferredPrompt = null;
    if (outcome === "accepted") installBtn.hidden = true;
  } else if (isIos) {
    iosTip.hidden = !iosTip.hidden;
  }
});
iosTip.querySelector(".ios-close").addEventListener("click", () => { iosTip.hidden = true; });

// ------------------------------------------------------------ motion
// Only when the page set .anim (no "reduce motion" preference). Sections fade in as they
// scroll into view, the chart's bars grow and its numbers count up, and the Telugu outline
// behind the title drifts a little slower than the page.
const root = document.documentElement;
if (root.classList.contains("anim") && !("IntersectionObserver" in window)) root.classList.remove("anim");

function countUp(el, to, { decimals = 0, prefix = "", suffix = "", delay = 0, duration = 1000 } = {}) {
  const start = performance.now() + delay;
  const ease = (t) => 1 - Math.pow(1 - t, 3);
  const frame = (now) => {
    const t = Math.min(1, Math.max(0, (now - start) / duration));
    el.textContent = prefix + (to * ease(t)).toFixed(decimals) + suffix;
    if (t < 1) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

if (root.classList.contains("anim")) {
  document.querySelectorAll(".stagger").forEach((list) => {
    [...list.children].forEach((child, i) => child.style.setProperty("--i", i));
  });

  const io = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const el = entry.target;
      el.classList.add("in");
      io.unobserve(el);
      if (el.matches(".acc")) {
        el.querySelectorAll(".acc-val").forEach((val) => {
          const i = Number(val.parentElement.style.getPropertyValue("--i")) || 0;
          countUp(val, Number(val.dataset.to), {
            prefix: val.closest(".goal") ? "~" : "", suffix: "%", delay: i * 140 + 350, duration: 1100,
          });
        });
      }
    }
  }, { threshold: 0.15, rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".section > *").forEach((el) => io.observe(el));

  // The hero's "97.1%": count up from 0 while the hero rises in.
  const first = document.querySelector(".metric dd")?.firstChild;
  if (first && first.nodeType === Node.TEXT_NODE) {
    const target = parseFloat(first.textContent);
    const decimals = (first.textContent.split(".")[1] || "").trim().length;
    if (!Number.isNaN(target)) {
      const span = document.createElement("b");   // not <span>: ".metric span" is the small caption style
      first.replaceWith(span);
      countUp(span, target, { decimals, delay: 500, duration: 1400 });
    }
  }

  const mark = document.querySelector(".watermark");
  let queued = false;
  window.addEventListener("scroll", () => {
    if (queued || !mark) return;
    queued = true;
    requestAnimationFrame(() => {
      mark.style.setProperty("--py", `${Math.min(window.scrollY, 900) * 0.3}px`);
      queued = false;
    });
  }, { passive: true });
}
