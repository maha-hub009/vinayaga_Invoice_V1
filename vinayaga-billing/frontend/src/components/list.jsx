import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { Button } from "./ui";

export function SearchBox({ value, onChange, placeholder = "Search…" }) {
  return (
    <div className="relative">
      <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
      <input
        type="search"
        aria-label={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
      />
    </div>
  );
}

export function SortHeader({ field, ordering, onSort, children, className = "" }) {
  const active = ordering === field || ordering === `-${field}`;
  const desc = ordering === `-${field}`;
  return (
    <th scope="col" className={`px-3 py-3 font-medium ${className}`} aria-sort={active ? (desc ? "descending" : "ascending") : "none"}>
      <button type="button" onClick={() => onSort(field)} className="inline-flex items-center gap-1 hover:text-slate-800">
        {children}
        {active && (desc ? <ArrowDown size={14} /> : <ArrowUp size={14} />)}
      </button>
    </th>
  );
}

export function Pagination({ count, page, pageSize = 25, onPage }) {
  if (!count) return null;
  const pages = Math.max(1, Math.ceil(count / pageSize));
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, count);
  return (
    <div className="flex items-center justify-between gap-3 px-5 py-3 border-t border-slate-100 text-sm text-slate-600">
      <span>Showing {from}–{to} of {count}</span>
      <div className="flex items-center gap-2">
        <Button variant="secondary" aria-label="Previous page" disabled={page <= 1} onClick={() => onPage(page - 1)}><ChevronLeft size={16} /></Button>
        <span>Page {page} of {pages}</span>
        <Button variant="secondary" aria-label="Next page" disabled={page >= pages} onClick={() => onPage(page + 1)}><ChevronRight size={16} /></Button>
      </div>
    </div>
  );
}

export function StatusBadge({ active, activeLabel = "Active", inactiveLabel = "Inactive" }) {
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${active ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-600"}`}>
      {active ? activeLabel : inactiveLabel}
    </span>
  );
}

export function EmptyState({ title, message, action }) {
  return (
    <div className="text-center py-12 px-4">
      <p className="font-medium">{title}</p>
      {message && <p className="text-sm text-slate-500 mt-1">{message}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
