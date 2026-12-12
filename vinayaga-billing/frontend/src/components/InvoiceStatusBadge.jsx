const STYLES = {
  draft: ["Draft", "bg-slate-100 text-slate-600"],
  finalized: ["Finalized", "bg-blue-100 text-blue-700"],
  sent: ["Sent", "bg-indigo-100 text-indigo-700"],
  partially_paid: ["Partially paid", "bg-amber-100 text-amber-800"],
  paid: ["Paid", "bg-green-100 text-green-700"],
  overdue: ["Overdue", "bg-red-100 text-red-700"],
  cancelled: ["Cancelled", "bg-slate-200 text-slate-500 line-through"],
};

export const STATUS_OPTIONS = Object.entries(STYLES).map(([value, [label]]) => ({ value, label }));

export default function InvoiceStatusBadge({ status }) {
  const [label, cls] = STYLES[status] || [status, "bg-slate-100 text-slate-600"];
  return <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${cls}`}>{label}</span>;
}
