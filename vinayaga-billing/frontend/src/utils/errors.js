function firstString(value) {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) {
    for (const v of value) {
      const s = firstString(v);
      if (s) return s;
    }
  } else if (value && typeof value === "object") {
    for (const v of Object.values(value)) {
      const s = firstString(v);
      if (s) return s;
    }
  }
  return null;
}

export function errorMessage(err, fallback = "Something went wrong. Please try again.") {
  if (err?.message === "Network Error") return "Cannot reach the server. Is the backend running?";
  const d = err?.response?.data;
  if (!d || typeof d !== "object") return fallback;
  if (d.detail && typeof d.detail === "string") return d.detail;
  return firstString(d) || fallback;
}

// Puts simple server-side validation errors next to the matching form fields.
// Nested errors (such as per-line errors) are skipped. Returns true if any were set.
export function applyFieldErrors(err, setError) {
  const d = err?.response?.data;
  if (!d || typeof d !== "object") return false;
  let any = false;
  for (const [field, value] of Object.entries(d)) {
    if (field === "detail" || field === "non_field_errors") continue;
    const flat = typeof value === "string" ? value : Array.isArray(value) && value.every((v) => typeof v === "string") ? value.join(" ") : null;
    if (flat === null) continue;
    setError(field, { type: "server", message: flat });
    any = true;
  }
  return any;
}
