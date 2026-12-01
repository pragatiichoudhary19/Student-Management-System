/* Client-side validation. Mirrors backend/models.py (the backend is the authority). */
"use strict";

const Validation = (() => {
  const OPTIONS = {
    course: ["B.Tech", "B.E.", "M.Tech", "BCA", "MCA", "B.Sc", "M.Sc", "BBA", "MBA", "B.Com"],
    gender: ["Male", "Female", "Other", "Prefer not to say"],
    status: ["Active", "Inactive"],
    year: ["1", "2", "3", "4", "5"],
    semester: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"],
  };

  const LABELS = {
    full_name: "Full name", roll_number: "Roll number", email: "Email address",
    phone: "Phone number", course: "Course", branch: "Branch", year: "Year",
    semester: "Semester", gender: "Gender", address: "Address", status: "Status",
  };

  const EMAIL_RE = /^[A-Za-z0-9_%+-]+(\.[A-Za-z0-9_%+-]+)*@([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}$/;
  const PHONE_RE = /^\+?[0-9]{10,15}$/;
  const ROLL_RE = /^[A-Z0-9][A-Z0-9/-]{1,19}$/;
  const NAME_RE = /^\p{L}[\p{L}\p{M} .'-]*$/u;

  const between = (value, min, max) => value.length >= min && value.length <= max;

  const RULES = {
    full_name(v) {
      const name = v.replace(/\s+/g, " ");
      return between(name, 2, 100) && NAME_RE.test(name) ? "" : "Use 2-100 characters: letters, spaces, . ' or - only.";
    },
    roll_number: (v) => ROLL_RE.test(v.toUpperCase()) ? "" : "Use 2-20 letters or digits (- and / allowed after the first).",
    email: (v) => v.length <= 254 && EMAIL_RE.test(v) ? "" : "Enter a valid email address, e.g. name@example.com.",
    phone: (v) => PHONE_RE.test(v.replace(/[ ()-]/g, "")) ? "" : "Enter 10-15 digits, optionally starting with +.",
    branch: (v) => between(v, 2, 80) ? "" : "Branch must be 2-80 characters.",
    address: (v) => between(v, 5, 300) ? "" : "Address must be 5-300 characters.",
  };

  /** Validate one field. `data` is needed for the year/semester cross-check. */
  function validateField(field, data) {
    const value = String(data[field] ?? "").trim();
    if (!value) return `${LABELS[field]} is required.`;
    if (OPTIONS[field] && !OPTIONS[field].includes(value)) return `Select a valid ${LABELS[field].toLowerCase()}.`;
    if (field === "semester" && data.year) {
      const year = Number(data.year);
      if (![2 * year - 1, 2 * year].includes(Number(value))) {
        return `Year ${year} has semesters ${2 * year - 1} and ${2 * year}.`;
      }
    }
    return RULES[field] ? RULES[field](value) : "";
  }

  /** Validate everything; returns {field: message} for invalid fields only. */
  function validateStudent(data) {
    const errors = {};
    Object.keys(LABELS).forEach((field) => {
      const message = validateField(field, data);
      if (message) errors[field] = message;
    });
    return errors;
  }

  return { OPTIONS, FIELDS: Object.keys(LABELS), validateField, validateStudent };
})();
