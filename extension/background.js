// Background service worker: opens the side panel, adds the right-click menu, and
// translates messages for the "Translate" buttons inside WhatsApp Web.
import { translate } from "./api.js";

const MENU_ID = "bhashify-translate";

// Clicking the toolbar icon opens the side panel.
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: MENU_ID,
    title: "Translate with Bhashify",
    contexts: ["selection"],
    documentUrlPatterns: ["https://web.whatsapp.com/*"],
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId !== MENU_ID || !info.selectionText) return;
  // sidePanel.open must run straight away, while Chrome still counts the click.
  chrome.sidePanel.open({ windowId: tab.windowId }).catch(() => {});
  chrome.storage.session.set({ pendingTranslate: { text: info.selectionText.trim(), at: Date.now() } });
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type !== "translate") return false;
  translate(msg.text, undefined, Array.isArray(msg.context) ? msg.context : [])
    .then((r) => sendResponse({ ok: true, ...r }))
    .catch((err) => sendResponse({ ok: false, error: err.message }));
  return true; // answer asynchronously
});
