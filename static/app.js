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
