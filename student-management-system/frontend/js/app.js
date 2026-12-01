/* Shared utilities (API client, toasts, sidebar) and the dashboard page. */
"use strict";

const App = (() => {
  class ApiError extends Error {
    constructor(message, status = 0, errors = {}) {
      super(message);
      this.status = status;
      this.errors = errors;
    }
  }

  /** fetch() wrapper: returns the JSON body or throws an ApiError with a readable message. */
  async function api(path, { method = "GET", body, signal } = {}) {
    const timeout = AbortSignal.timeout(10000);
    let response;
    try {
      response = await fetch(`/api${path}`, {
        method,
        headers: body ? { "Content-Type": "application/json" } : {},
        body: body ? JSON.stringify(body) : undefined,
        signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      });
    } catch (error) {
      if (signal?.aborted) throw error; // cancelled on purpose by the caller
      throw new ApiError("Cannot reach the server. Check that the Flask app is running.");
    }
    let payload;
    try {
      payload = await response.json();
    } catch {
      throw new ApiError("The server sent an invalid response.", response.status);
    }
    if (!response.ok || !payload.success) {
      throw new ApiError(payload.message || "The request failed.", response.status, payload.errors);
    }
    return payload;
  }

  /** Create an element. Text is set with textContent, so user data is never parsed as HTML. */
  function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  }

  function toast(message, type = "success") {
    const container = document.getElementById("toasts");
    const close = el("button", { type: "button", className: "toast-close", textContent: "✕", ariaLabel: "Dismiss" });
    const item = el("div", { className: `toast toast-${type}` }, el("span", { textContent: message }), close);
    const remove = () => {
      item.remove();
      if (!container.children.length && container.matches?.(":popover-open")) container.hidePopover();
    };
    close.addEventListener("click", remove);
    container.append(item);
    if (container.showPopover) {
      // Re-open so toasts sit above any open dialog.
      if (container.matches(":popover-open")) container.hidePopover();
      container.showPopover();
    }
    setTimeout(remove, type === "error" ? 6000 : 3500);
  }

  /** SQLite timestamps are UTC without a zone marker. */
  function formatDate(timestamp) {
    return new Date(`${timestamp.replace(" ", "T")}Z`)
      .toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  }

  function initials(name) {
    return name.split(" ").slice(0, 2).map((part) => part[0]).join("").toUpperCase();
  }

  function initSidebar() {
    const button = document.getElementById("menu-btn");
    const setOpen = (open) => {
      document.body.classList.toggle("sidebar-open", open);
      button.setAttribute("aria-expanded", String(open));
    };
    button.addEventListener("click", () => setOpen(!document.body.classList.contains("sidebar-open")));
    document.getElementById("backdrop").addEventListener("click", () => setOpen(false));
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") setOpen(false); });
  }

  return { api, el, toast, formatDate, initials, initSidebar };
})();

/* ---------- Dashboard ---------- */
async function loadDashboard() {
  const { api, el, toast, formatDate, initials } = App;
  const byId = (id) => document.getElementById(id);
  byId("dash-error").hidden = true;
  byId("dash-content").hidden = false;
  try {
    const { data } = await api("/stats");
    byId("stat-total").textContent = data.total;
    byId("stat-active").textContent = data.active;
    byId("stat-inactive").textContent = data.inactive;
    byId("stat-new").textContent = data.new_last_30_days;
    byId("stat-active-note").textContent = data.total
      ? `${Math.round((data.active / data.total) * 100)}% of all students` : "No students yet";

    const recent = data.recent_students.map((s) =>
      el("li", {},
        el("span", { className: "avatar", textContent: initials(s.full_name) }),
        el("div", { className: "recent-info" },
          el("strong", { textContent: s.full_name }),
          el("span", { textContent: `${s.roll_number} · ${s.course}, ${s.branch}` })),
        el("time", { textContent: formatDate(s.created_at) })));
    byId("recent-list").replaceChildren(...(recent.length ? recent
      : [el("li", { className: "state", textContent: "No students yet. Add your first record." })]));

    const courses = data.by_course.map((c) =>
      el("li", {},
        el("div", { className: "course-row" },
          el("span", { textContent: c.course }), el("strong", { textContent: c.count })),
        el("progress", { max: data.total, value: c.count, ariaLabel: `${c.course}: ${c.count} students` })));
    byId("course-list").replaceChildren(...(courses.length ? courses
      : [el("li", { className: "state", textContent: "Nothing to show yet." })]));
  } catch (error) {
    byId("dash-content").hidden = true;
    byId("dash-error").hidden = false;
    byId("dash-error-text").textContent = error.message;
    toast(error.message, "error");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  App.initSidebar();
  if (document.body.dataset.page === "dashboard") {
    document.getElementById("dash-retry").addEventListener("click", loadDashboard);
    loadDashboard();
  }
});
