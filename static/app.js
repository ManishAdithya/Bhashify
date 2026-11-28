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
