/* Students page: list, search/filter/sort, and create/read/update/delete. */
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const { api, el, toast, formatDate, initials } = App;
  const byId = (id) => document.getElementById(id);

  const form = byId("student-form");
  const studentModal = byId("student-modal");
  const viewModal = byId("view-modal");
  const deleteModal = byId("delete-modal");
  const filters = {
    search: byId("search"), course: byId("filter-course"), year: byId("filter-year"),
    status: byId("filter-status"), sort: byId("sort"),
  };

  let editingId = null;      // null means "adding"
  let pendingDelete = null;
  let listRequest = null;    // lets a newer search cancel an older one
  let busy = false;          // blocks closing a dialog while saving or deleting

  /* ---------- Dropdowns ---------- */
  function fillSelect(select, values, placeholder, label = (v) => v) {
    select.replaceChildren(
      el("option", { value: "", textContent: placeholder }),
      ...values.map((v) => el("option", { value: v, textContent: label(v) })));
  }
  const O = Validation.OPTIONS;
  fillSelect(filters.course, O.course, "All courses");
  fillSelect(filters.year, O.year, "All years", (y) => `Year ${y}`);
  fillSelect(filters.status, O.status, "All statuses");
  fillSelect(form.elements.course, O.course, "Select course");
  fillSelect(form.elements.year, O.year, "Select year");
  fillSelect(form.elements.semester, O.semester, "Select semester");
  fillSelect(form.elements.gender, O.gender, "Select gender");
  fillSelect(form.elements.status, O.status, "Select status");

  /* ---------- List ---------- */
  function showState(name) {
    byId("loading").hidden = name !== "loading";
    byId("empty").hidden = name !== "empty";
    byId("table-wrap").hidden = name !== "table";
  }

  function showEmpty(title, text, buttonText, action) {
    byId("empty-title").textContent = title;
    byId("empty-text").textContent = text;
    byId("empty-action").textContent = buttonText;
    byId("empty-action").onclick = action;
    showState("empty");
  }

  const hasActiveFilters = () =>
    ["search", "course", "year", "status"].some((key) => filters[key].value.trim());

  async function loadStudents({ showSpinner = true } = {}) {
    listRequest?.abort();
    const controller = new AbortController();
    listRequest = controller;

    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, input]) => {
      if (input.value.trim()) params.set(key, input.value.trim());
    });
    if (showSpinner) showState("loading");
    byId("result-count").textContent = "";

    try {
      const { data } = await api(`/students?${params}`, { signal: controller.signal });
      if (controller !== listRequest) return;
      byId("result-count").textContent = `${data.length} ${data.length === 1 ? "student" : "students"}`;
      byId("student-rows").replaceChildren(...data.map(buildRow));
      if (data.length) showState("table");
      else if (hasActiveFilters()) {
        showEmpty("No matching students", "Try a different search or clear the filters.", "Clear filters", clearFilters);
      } else showEmpty("No students yet", "Register your first student to get started.", "Add student", openAdd);
    } catch (error) {
      if (controller.signal.aborted) return;
      showEmpty("Could not load students", error.message, "Try again", () => loadStudents());
      toast(error.message, "error");
    }
  }

  function buildRow(s) {
    const cell = (label, ...content) => {
      const td = el("td", {}, ...content);
      td.dataset.label = label; // shown as a caption in the mobile card layout
      return td;
    };
    const action = (text, className, handler) => {
      const button = el("button", { type: "button", className: `btn btn-sm ${className}`, textContent: text });
      button.setAttribute("aria-label", `${text} ${s.full_name}`);
      button.addEventListener("click", () => handler(s, button));
      return button;
    };
    return el("tr", {},
      cell("Student", el("div", { className: "student-cell" },
        el("span", { className: "avatar", textContent: initials(s.full_name) }),
        el("div", {}, el("strong", { textContent: s.full_name }), el("span", { textContent: s.email })))),
      cell("Roll number", s.roll_number),
      cell("Course", el("div", { className: "stack" },
        el("span", { textContent: s.course }), el("small", { textContent: s.branch }))),
      cell("Year / Sem", `Year ${s.year} · Sem ${s.semester}`),
      cell("Phone", s.phone),
      cell("Status", el("span", { className: `badge badge-${s.status.toLowerCase()}`, textContent: s.status })),
      cell("Actions", el("div", { className: "actions" },
        action("View", "", openView), action("Edit", "", openEdit), action("Delete", "btn-danger-soft", askDelete))));
  }

  function clearFilters() {
    ["search", "course", "year", "status"].forEach((key) => { filters[key].value = ""; });
    filters.sort.value = "name_asc";
    loadStudents();
  }

  let searchTimer;
  filters.search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadStudents({ showSpinner: false }), 300);
  });
  [filters.course, filters.year, filters.status, filters.sort]
    .forEach((select) => select.addEventListener("change", () => loadStudents()));
  byId("clear-filters").addEventListener("click", () => { clearTimeout(searchTimer); clearFilters(); });

  /* ---------- Form helpers ---------- */
  const formData = () =>
    Object.fromEntries(Validation.FIELDS.map((f) => [f, form.elements[f].value.trim()]));

  function setFieldError(field, message) {
    const input = form.elements[field];
    if (!input) return;
    byId(`${field}-error`).textContent = message;
    input.setAttribute("aria-invalid", message ? "true" : "false");
  }

  function showErrors(errors) {
    Validation.FIELDS.forEach((f) => setFieldError(f, errors[f] || ""));
    const first = Validation.FIELDS.find((f) => errors[f]);
    if (first) form.elements[first].focus();
  }

  function setFormAlert(message) {
    byId("form-alert").textContent = message;
    byId("form-alert").hidden = !message;
  }

  // Validate a field when the user leaves it, then live while fixing an error.
  Validation.FIELDS.forEach((field) => {
    const input = form.elements[field];
    input.addEventListener("blur", () => {
      if (input.value.trim()) setFieldError(field, Validation.validateField(field, formData()));
    });
    input.addEventListener("input", () => {
      if (input.getAttribute("aria-invalid") === "true") {
        setFieldError(field, Validation.validateField(field, formData()));
      }
    });
  });
  form.elements.year.addEventListener("change", () => {
    if (form.elements.semester.value) {
      setFieldError("semester", Validation.validateField("semester", formData()));
    }
  });

  function openForm(title, student) {
    form.reset();
    showErrors({});
    setFormAlert("");
    byId("modal-title").textContent = title;
    byId("form-fields").disabled = false;
    editingId = student ? student.id : null;
    if (student) Validation.FIELDS.forEach((f) => { form.elements[f].value = student[f]; });
    else form.elements.status.value = "Active";
    byId("save-btn").textContent = student ? "Save changes" : "Register student";
    studentModal.showModal();
    form.elements.full_name.focus();
  }

  function openAdd() { openForm("Add student", null); }

  /** Fetch the latest copy of one record, with the clicked button showing progress. */
  async function fetchStudent(id, button) {
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      return (await api(`/students/${id}`)).data;
    } catch (error) {
      toast(error.message, "error");
      if (error.status === 404) loadStudents();
      return null;
    } finally {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  }

  const anyDialogOpen = () => Boolean(document.querySelector("dialog[open]"));

  async function openEdit(row, button) {
    const student = await fetchStudent(row.id, button);
    if (student && !anyDialogOpen()) openForm("Edit student", student);
  }

  async function openView(row, button) {
    const s = await fetchStudent(row.id, button);
    if (!s || anyDialogOpen()) return;
    const rows = [
      ["Full name", s.full_name], ["Roll number", s.roll_number], ["Email", s.email], ["Phone", s.phone],
      ["Course", s.course], ["Branch", s.branch], ["Year / Semester", `Year ${s.year} · Semester ${s.semester}`],
      ["Gender", s.gender], ["Status", s.status], ["Address", s.address],
      ["Registered", formatDate(s.created_at)], ["Last updated", formatDate(s.updated_at)],
    ];
    byId("view-details").replaceChildren(
      ...rows.flatMap(([k, v]) => [el("dt", { textContent: k }), el("dd", { textContent: v })]));
    viewModal.showModal();
  }

  /* ---------- Create / update ---------- */
  function setBusy(button, isBusy) {
    busy = isBusy;
    button.disabled = isBusy;
    button.classList.toggle("is-loading", isBusy);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return;
    setFormAlert("");
    const data = formData();
    const errors = Validation.validateStudent(data);
    showErrors(errors);
    if (Object.keys(errors).length) {
      setFormAlert("Please correct the highlighted fields.");
      return;
    }
    const saveButton = byId("save-btn");
    setBusy(saveButton, true);
    byId("form-fields").disabled = true;
    try {
      const result = await api(editingId ? `/students/${editingId}` : "/students",
        { method: editingId ? "PUT" : "POST", body: data });
      studentModal.close();
      toast(result.message);
      loadStudents();
    } catch (error) {
      byId("form-fields").disabled = false; // must be enabled before a field can take focus
      setFormAlert(error.message);
      showErrors(error.errors || {});
      toast(error.message, "error");
    } finally {
      byId("form-fields").disabled = false;
      setBusy(saveButton, false);
    }
  });

  /* ---------- Delete ---------- */
  function askDelete(student) {
    pendingDelete = student;
    byId("delete-text").textContent =
      `This permanently deletes ${student.full_name} (${student.roll_number}). This cannot be undone.`;
    deleteModal.showModal();
  }

  byId("confirm-delete").addEventListener("click", async () => {
    if (!pendingDelete || busy) return;
    const button = byId("confirm-delete");
    setBusy(button, true);
    try {
      const result = await api(`/students/${pendingDelete.id}`, { method: "DELETE" });
      deleteModal.close();
      toast(result.message);
      loadStudents();
    } catch (error) {
      deleteModal.close();
      toast(error.message, "error");
      if (error.status === 404) loadStudents();
    } finally {
      setBusy(button, false);
    }
  });

  /* ---------- Dialog closing ---------- */
  document.querySelectorAll("[data-close]").forEach((button) => {
    button.addEventListener("click", () => { if (!busy) button.closest("dialog").close(); });
  });
  document.querySelectorAll("dialog").forEach((dialog) => {
    dialog.addEventListener("cancel", (event) => { if (busy) event.preventDefault(); });
  });

  byId("add-btn").addEventListener("click", openAdd);

  loadStudents();

  // The dashboard's "Add student" button links here with ?add=1.
  if (new URLSearchParams(location.search).has("add")) {
    history.replaceState(null, "", location.pathname);
    openAdd();
  }
});
