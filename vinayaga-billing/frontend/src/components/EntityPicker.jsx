import { useEffect, useRef, useState } from "react";
import api from "../api";

// Type-ahead picker backed by a list endpoint (customers, products…). Calls onChange(record).
export default function EntityPicker({
  endpoint, params = {}, value, onChange, getLabel, getSub, placeholder = "Search…", id, ariaLabel,
}) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const counter = useRef(0);
  const paramsKey = JSON.stringify(params);

  useEffect(() => {
    if (!open) return undefined;
    const run = ++counter.current;
    const t = setTimeout(async () => {
      setLoading(true);
      setFailed(false);
      try {
        const { data } = await api.get(endpoint, { params: { ...params, search: text || undefined, page_size: 10 } });
        if (run === counter.current) setResults(data.results || []);
      } catch {
        if (run === counter.current) setFailed(true);
      } finally {
        if (run === counter.current) setLoading(false);
      }
    }, 250);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, text, endpoint, paramsKey]);

  const choose = (record) => {
    onChange(record);
    setText("");
    setOpen(false);
  };

  return (
    <div className="relative" onBlur={() => setTimeout(() => setOpen(false), 150)}>
      <input
        id={id}
        aria-label={ariaLabel}
        role="combobox"
        aria-expanded={open}
        aria-autocomplete="list"
        autoComplete="off"
        value={open ? text : value ? getLabel(value) : ""}
        placeholder={value && open ? getLabel(value) : placeholder}
        onFocus={() => setOpen(true)}
        onChange={(e) => { setText(e.target.value); setOpen(true); }}
        onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}
        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
      />
      {open && (
        <ul role="listbox" className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-slate-200 bg-white shadow-lg">
          {loading && <li className="px-3 py-2 text-sm text-slate-500">Searching…</li>}
          {failed && <li className="px-3 py-2 text-sm text-red-600">Could not load results.</li>}
          {!loading && !failed && results.length === 0 && <li className="px-3 py-2 text-sm text-slate-500">No matches.</li>}
          {results.map((r) => (
            <li
              key={r.id}
              role="option"
              aria-selected={value?.id === r.id}
              onMouseDown={(e) => { e.preventDefault(); choose(r); }}
              className="cursor-pointer px-3 py-2 text-sm hover:bg-brand-50"
            >
              <div className="font-medium">{getLabel(r)}</div>
              {getSub && <div className="text-xs text-slate-500">{getSub(r)}</div>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
