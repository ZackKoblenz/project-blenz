"use strict";
(function () {
  const STORAGE_KEY = "blenz-alerts";
  const STYLE_ID = "blenz-alerts-style";
  let prevInbox = null;
  let toastEl = null;
  let toastTimer = null;

  function hasNotificationApi() {
    return typeof window !== "undefined" && "Notification" in window;
  }

  function permission() {
    if (!hasNotificationApi()) return "unsupported";
    try { return Notification.permission || "default"; } catch (e) { return "unsupported"; }
  }

  function isEnabled() {
    try {
      const v = localStorage.getItem(STORAGE_KEY);
      return v === "1" || v === "true" || v === "on";
    } catch (e) {
      return false;
    }
  }

  function setEnabled(on) {
    try { localStorage.setItem(STORAGE_KEY, on ? "1" : "0"); } catch (e) { /* ignore */ }
  }

  function injectStyle() {
    if (document.getElementById(STYLE_ID)) return;
    const style = el("style", null, `
      .alerts-box { margin:14px 10px 0; }
      .alerts-toggle { display:flex; align-items:center; justify-content:space-between; gap:10px;
        width:100%; padding:8px 10px; border-radius:10px; border:1px solid var(--rule);
        background:var(--tile); color:var(--paper); cursor:pointer; text-align:left; font-size:14px; }
      .alerts-toggle:hover { border-color:var(--mist); }
      .alerts-label { font-weight:700; }
      .alerts-pill { width:34px; height:20px; border-radius:20px; background:var(--rule);
        position:relative; flex:none; transition:background .15s; }
      .alerts-pill::after { content:""; position:absolute; top:3px; left:3px; width:14px; height:14px;
        border-radius:50%; background:var(--paper); transition:transform .15s; }
      .alerts-toggle[aria-checked="true"] .alerts-pill { background:var(--marigold); }
      .alerts-toggle[aria-checked="true"] .alerts-pill::after { transform:translateX(14px); background:var(--ink); }
      .alerts-status { margin:6px 2px 0; font-size:12px; color:var(--mist); }
      .alerts-status.ok { color:var(--mint); }
      .alerts-status.denied { color:var(--coral); }
      .blenz-toast { position:fixed; right:20px; bottom:20px; z-index:40; display:flex; align-items:center;
        gap:12px; max-width:min(380px, calc(100vw - 24px)); padding:12px 14px; background:var(--deck);
        color:var(--paper); border:1px solid var(--rule); border-left:3px solid var(--marigold);
        border-radius:12px; box-shadow:0 10px 30px rgba(0,0,0,.45); font-size:14px; }
      .blenz-toast-msg { flex:1; min-width:0; }
      .blenz-toast a { color:var(--marigold); font-weight:700; white-space:nowrap; text-decoration:underline; text-underline-offset:3px; }
      .blenz-toast button { border:0; background:transparent; color:var(--mist); cursor:pointer;
        font-size:18px; line-height:1; padding:4px 8px; border-radius:8px; flex:none; }
      .blenz-toast button:hover { background:var(--tile); color:var(--paper); }
      @media (max-width:900px) {
        .alerts-toggle { min-height:44px; padding:10px 12px; }
        .blenz-toast { left:12px; right:12px; bottom:max(12px, env(safe-area-inset-bottom)); max-width:none; }
        .blenz-toast a, .blenz-toast button { min-height:44px; min-width:44px;
          display:inline-flex; align-items:center; justify-content:center; }
      }`);
    style.id = STYLE_ID;
    document.head.append(style);
  }

  function dismissToast() {
    if (toastTimer) { clearTimeout(toastTimer); toastTimer = null; }
    if (toastEl) { toastEl.remove(); toastEl = null; }
  }

  function showToast(count) {
    injectStyle();
    dismissToast();
    const msg = count + (count === 1 ? " pitch waiting" : " pitches waiting");
    const toast = el("div", "blenz-toast");
    toast.setAttribute("role", "status");
    const link = el("a", null, "Open Inbox");
    link.href = "#/inbox";
    link.addEventListener("click", dismissToast);
    const close = el("button", null, "\u00d7");
    close.type = "button";
    close.setAttribute("aria-label", "Dismiss notification");
    close.addEventListener("click", dismissToast);
    toast.append(el("span", "blenz-toast-msg", msg), link, close);
    document.body.append(toast);
    toastEl = toast;
    toastTimer = setTimeout(dismissToast, 15000);
  }

  window.setupNotifications = function setupNotifications(container) {
    if (!container) return;
    injectStyle();
    container.replaceChildren();
    const box = el("div", "alerts-box");
    const btn = el("button", "alerts-toggle");
    btn.type = "button";
    btn.setAttribute("role", "switch");
    btn.append(el("span", "alerts-label", "Alerts"), el("span", "alerts-pill"));
    const status = el("div", "alerts-status");
    status.setAttribute("role", "status");
    box.append(btn, status);
    container.append(box);

    function render() {
      const on = isEnabled();
      const perm = permission();
      btn.setAttribute("aria-checked", on ? "true" : "false");
      status.className = "alerts-status";
      if (perm === "unsupported") {
        status.textContent = on ? "In-app alerts on (browser unsupported)" : "Browser alerts unavailable";
      } else if (perm === "denied") {
        status.classList.add("denied");
        status.textContent = on ? "In-app only (blocked in browser)" : "Blocked in browser settings";
      } else if (on) {
        status.classList.add("ok");
        status.textContent = perm === "granted" ? "Desktop & in-app alerts on" : "In-app on (allow browser prompt)";
      } else {
        status.textContent = "Notify on new pitches";
      }
    }

    btn.addEventListener("click", async () => {
      const next = !isEnabled();
      setEnabled(next);
      if (next && permission() === "default") {
        try { await Notification.requestPermission(); } catch (e) { /* ignore */ }
      }
      render();
    });

    render();
  };

  window.updateNotifications = function updateNotifications(data) {
    if (!data || typeof data.inbox !== "number") return;
    const inbox = data.inbox;
    document.title = inbox > 0 ? "(" + inbox + ") Project Blenz" : "Project Blenz";
    if (prevInbox === null) {
      prevInbox = inbox;
      return;
    }
    if (inbox === 0) dismissToast();
    if (inbox > prevInbox && isEnabled()) {
      const title = "Project Blenz \u2014 " + inbox + (inbox === 1 ? " pitch waiting" : " pitches waiting");
      if (permission() === "granted") {
        try {
          const n = new Notification(title);
          n.onclick = () => { window.focus(); location.hash = "#/inbox"; n.close(); };
        } catch (e) { /* mobile browsers may disallow direct constructor */ }
      }
      showToast(inbox);
    }
    prevInbox = inbox;
  };
})();
