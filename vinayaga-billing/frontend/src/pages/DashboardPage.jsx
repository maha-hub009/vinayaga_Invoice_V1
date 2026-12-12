import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CheckCircle2, Circle, Contact, FileText, Package, Plus } from "lucide-react";
import api from "../api";
import { useAuth } from "../auth/AuthContext";
import { useCompany } from "../auth/CompanyContext";
import InvoiceStatusBadge from "../components/InvoiceStatusBadge";
import { EmptyState } from "../components/list";
import { Alert, Button, Card, PageHeader, Spinner } from "../components/ui";
import { formatDate, formatINR } from "../utils/format";
import { errorMessage } from "../utils/errors";

function KpiCard({ label, value, tone = "default" }) {
  const toneCls = {
    default: "text-slate-900",
    success: "text-emerald-700",
    warn: "text-amber-700",
  }[tone] || "text-slate-900";

  return (
    <Card>
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-1.5 text-2xl font-semibold tabular-nums ${toneCls}`}>{formatINR(value)}</div>
    </Card>
  );
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { company } = useCompany();
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .get("/dashboard/summary/")
      .then(({ data }) => {
        if (active) {
          setSummary(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (!company || (loading && !summary)) return <Spinner />;

  const checklist = [
    { done: !!company.address, label: "Add the registered business address" },
    { done: !!company.pin_code, label: "Add the PIN code" },
    { done: !!company.phone, label: "Add a contact phone number" },
    { done: !!company.gstin && company.gstin_verified, label: "Verify the GSTIN against your GST registration" },
    { done: !!company.authorized_signatory, label: "Add the authorized signatory" },
    { done: !!company.logo, label: "Upload the company logo" },
  ];
  const remaining = checklist.filter((c) => !c.done).length;
  const isAdmin = user.role === "admin";

  const totals = summary?.totals || { total_invoiced: "0.00", amount_received: "0.00", outstanding_balance: "0.00" };
  const counts = summary?.status_counts || {};
  const gst = summary?.gst_summary || {
    taxable_total: "0.00",
    cgst_total: "0.00",
    sgst_total: "0.00",
    igst_total: "0.00",
    total_tax: "0.00",
  };
  const chartData = (summary?.monthly_sales || []).map((m) => ({
    month: m.month,
    Invoiced: Number(m.invoiced || 0),
    Received: Number(m.received || 0),
  }));
  const recent = summary?.recent_invoices || [];

  const statusItems = [
    { key: "draft", label: "Draft" },
    { key: "finalized", label: "Finalized" },
    { key: "sent", label: "Sent" },
    { key: "partially_paid", label: "Partially paid" },
    { key: "paid", label: "Paid" },
    { key: "overdue", label: "Overdue" },
    { key: "cancelled", label: "Cancelled" },
  ];

  return (
    <>
      <PageHeader
        title={`Welcome${user.full_name ? `, ${user.full_name}` : ""}`}
        subtitle={company.name}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => navigate("/invoices/new")}>
              <Plus size={16} /> New invoice
            </Button>
            <Button variant="secondary" onClick={() => navigate("/products/new")}>
              <Package size={16} /> Add product
            </Button>
            <Button variant="secondary" onClick={() => navigate("/customers/new")}>
              <Contact size={16} /> Add customer
            </Button>
          </div>
        }
      />

      <div className="space-y-6">
        {error && <Alert>{error}</Alert>}

        <div className="grid gap-4 sm:grid-cols-3">
          <KpiCard label="Total invoiced" value={totals.total_invoiced} />
          <KpiCard label="Amount received" value={totals.amount_received} tone="success" />
          <KpiCard label="Outstanding balance" value={totals.outstanding_balance} tone="warn" />
        </div>

        <Card title="Invoice status breakdown" description="Click any status to filter your invoice list.">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
            {statusItems.map((s) => (
              <Link
                key={s.key}
                to={`/invoices?status=${encodeURIComponent(s.key)}`}
                className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 hover:border-brand-300 hover:bg-brand-50/40 transition-colors"
              >
                <div className="text-xl font-semibold tabular-nums">{counts[s.key] ?? 0}</div>
                <div className="mt-1">
                  <InvoiceStatusBadge status={s.key} />
                </div>
              </Link>
            ))}
          </div>
        </Card>

        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <Card title="Monthly sales vs. received" description="Last 6 months of issued invoices and recorded payments.">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 12 }} tickFormatter={(v) => `₹${v}`} />
                    <Tooltip formatter={(val) => formatINR(val)} />
                    <Bar dataKey="Invoiced" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Received" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <Card title="GST summary" description="From finalized, sent, paid & overdue invoices.">
            <dl className="divide-y divide-slate-100 text-sm">
              <div className="flex justify-between py-2">
                <dt className="text-slate-500">Taxable value</dt>
                <dd className="font-medium tabular-nums">{formatINR(gst.taxable_total)}</dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-500">CGST</dt>
                <dd className="tabular-nums">{formatINR(gst.cgst_total)}</dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-500">SGST</dt>
                <dd className="tabular-nums">{formatINR(gst.sgst_total)}</dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-500">IGST</dt>
                <dd className="tabular-nums">{formatINR(gst.igst_total)}</dd>
              </div>
              <div className="flex justify-between py-2.5 font-semibold">
                <dt>Total GST</dt>
                <dd className="tabular-nums">{formatINR(gst.total_tax)}</dd>
              </div>
            </dl>
          </Card>
        </div>

        <Card
          title="Recent invoices"
          actions={
            <Link to="/invoices" className="text-sm font-medium text-brand-600 hover:underline">
              View all →
            </Link>
          }
        >
          {recent.length === 0 ? (
            <EmptyState
              title="No invoices yet"
              message="Create your first invoice to see live figures and activity here."
              action={
                <Button onClick={() => navigate("/invoices/new")}>
                  <FileText size={16} /> New invoice
                </Button>
              }
            />
          ) : (
            <div className="overflow-x-auto -mx-5 -mb-5">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <th className="px-3 py-2.5 pl-5 font-medium">Invoice</th>
                    <th className="px-3 py-2.5 font-medium">Customer</th>
                    <th className="px-3 py-2.5 font-medium">Date</th>
                    <th className="px-3 py-2.5 font-medium text-right">Total</th>
                    <th className="px-3 py-2.5 pr-5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((inv) => (
                    <tr key={inv.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-2.5 pl-5">
                        <Link to={`/invoices/${inv.id}`} className="font-medium text-brand-700 hover:underline">
                          {inv.number || `Draft #${inv.id}`}
                        </Link>
                      </td>
                      <td className="px-3 py-2.5">{inv.bill_to_name}</td>
                      <td className="px-3 py-2.5 whitespace-nowrap">{formatDate(inv.invoice_date)}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums">{formatINR(inv.grand_total)}</td>
                      <td className="px-3 py-2.5 pr-5">
                        <InvoiceStatusBadge status={inv.display_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        {remaining > 0 && (
          <Card
            title="Company setup checklist"
            description={`${remaining} item(s) to finish before issuing official invoices.`}
          >
            <ul className="space-y-2">
              {checklist.map((c) => (
                <li key={c.label} className="flex items-center gap-2 text-sm">
                  {c.done ? (
                    <CheckCircle2 size={18} className="text-green-600" />
                  ) : (
                    <Circle size={18} className="text-slate-300" />
                  )}
                  <span className={c.done ? "text-slate-500" : ""}>{c.label}</span>
                </li>
              ))}
            </ul>
            {isAdmin ? (
              <Link to="/settings/company" className="inline-block mt-4 text-sm font-medium text-brand-600 hover:underline">
                Go to company settings →
              </Link>
            ) : (
              <p className="mt-4 text-sm text-slate-500">Ask an administrator to complete these in company settings.</p>
            )}
          </Card>
        )}
      </div>
    </>
  );
}