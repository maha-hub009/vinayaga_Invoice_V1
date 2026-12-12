import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Pencil, Plus } from "lucide-react";
import api from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { useCompany } from "../../auth/CompanyContext";
import { Alert, Button, Card, ConfirmDialog, PageHeader, Spinner } from "../../components/ui";
import { EmptyState, StatusBadge } from "../../components/list";
import InvoiceStatusBadge from "../../components/InvoiceStatusBadge";
import { formatDate, formatINR } from "../../utils/format";
import { errorMessage } from "../../utils/errors";

function Row({ label, children }) {
  return (
    <div className="py-2 sm:grid sm:grid-cols-3 sm:gap-4">
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className="text-sm sm:col-span-2 whitespace-pre-line break-words">{children || <span className="text-slate-400">—</span>}</dd>
    </div>
  );
}

export default function CustomerDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { company } = useCompany();
  const [customer, setCustomer] = useState(null);
  const [invoices, setInvoices] = useState([]);
  const [invLoading, setInvLoading] = useState(true);
  const [error, setError] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setError(null);
    api.get(`/customers/${id}/`).then(({ data }) => setCustomer(data)).catch((err) => setError(errorMessage(err)));
  }, [id]);

  useEffect(() => {
    setInvLoading(true);
    api.get("/invoices/", { params: { customer: id, page_size: 25, ordering: "-invoice_date" } })
      .then(({ data }) => setInvoices(data.results || []))
      .catch(() => setInvoices([]))
      .finally(() => setInvLoading(false));
  }, [id]);

  const summary = useMemo(() => {
    const active = invoices.filter((i) => i.status !== "cancelled" && i.status !== "draft");
    const billed = active.reduce((acc, i) => acc + Number(i.grand_total || 0), 0);
    const paid = active.reduce((acc, i) => acc + Number(i.amount_paid || 0), 0);
    const openBalance = active.reduce((acc, i) => acc + Number(i.balance_due || 0), 0);
    return { billed, paid, openBalance };
  }, [invoices]);

  const setArchived = async (archive) => {
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post(`/customers/${id}/${archive ? "archive" : "unarchive"}/`);
      setCustomer(data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      setConfirm(false);
    }
  };

  if (error && !customer) return <Alert>{error}</Alert>;
  if (!customer) return <Spinner />;
  const isAdmin = user.role === "admin";
  const terms = customer.payment_terms_days ?? company?.default_payment_terms_days;

  return (
    <>
      <PageHeader
        title={customer.name}
        subtitle={<StatusBadge active={!customer.is_archived} inactiveLabel="Archived" />}
        actions={
          <div className="flex flex-wrap gap-2">
            {!customer.is_archived && (
              <Button onClick={() => navigate("/invoices/new", { state: { customer } })}>
                <Plus size={16} /> New invoice
              </Button>
            )}
            <Button variant="secondary" onClick={() => navigate(`/customers/${id}/edit`)}><Pencil size={16} /> Edit</Button>
            {isAdmin && (customer.is_archived
              ? <Button variant="secondary" onClick={() => setArchived(false)} loading={busy}>Unarchive</Button>
              : <Button variant="secondary" onClick={() => setConfirm(true)}>Archive</Button>)}
          </div>
        }
      />
      <div className="space-y-6">
        {error && <Alert>{error}</Alert>}
        <Card title="Details">
          <dl className="divide-y divide-slate-100">
            <Row label="Contact person">{customer.contact_person}</Row>
            <Row label="Phone">{customer.phone}</Row>
            <Row label="Email">{customer.email}</Row>
            <Row label="GSTIN">{customer.gstin && <span className="font-mono">{customer.gstin}</span>}</Row>
            <Row label="State">{customer.state}</Row>
            <Row label="Country">{customer.country}</Row>
            <Row label="Billing address">{customer.billing_address}</Row>
            <Row label="Shipping address">{customer.shipping_address || (customer.billing_address && "Same as billing address")}</Row>
            <Row label="Payment terms">
              {terms != null && `${terms} days${customer.payment_terms_days == null ? " (company default)" : ""}`}
            </Row>
            <Row label="Notes">{customer.notes}</Row>
          </dl>
        </Card>

        <Card title="Invoices">
          <div className="grid gap-3 sm:grid-cols-3 mb-4 text-sm">
            <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
              <div className="text-slate-500">Issued total</div>
              <div className="text-base font-semibold tabular-nums mt-0.5">{formatINR(summary.billed)}</div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
              <div className="text-slate-500">Paid total</div>
              <div className="text-base font-semibold tabular-nums mt-0.5">{formatINR(summary.paid)}</div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
              <div className="text-slate-500">Open balance</div>
              <div className="text-base font-semibold tabular-nums mt-0.5">{formatINR(summary.openBalance)}</div>
            </div>
          </div>

          {invLoading ? <Spinner label="Loading invoices…" /> : invoices.length === 0 ? (
            <EmptyState
              title="No invoices for this customer yet"
              message="Create an invoice to track billing and balances here."
            />
          ) : (
            <div className="overflow-x-auto -mx-5 -mb-5">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <th className="px-3 py-2 pl-5 font-medium">Invoice</th>
                    <th className="px-3 py-2 font-medium">Date</th>
                    <th className="px-3 py-2 font-medium text-right">Total</th>
                    <th className="px-3 py-2 font-medium text-right">Balance</th>
                    <th className="px-3 py-2 pr-5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {invoices.map((inv) => (
                    <tr key={inv.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-2.5 pl-5">
                        <Link to={`/invoices/${inv.id}`} className="font-medium text-brand-700 hover:underline">
                          {inv.number || `Draft #${inv.id}`}
                        </Link>
                      </td>
                      <td className="px-3 py-2.5 whitespace-nowrap">{formatDate(inv.invoice_date)}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums">{formatINR(inv.grand_total)}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums">
                        {inv.status === "draft" || inv.status === "cancelled" ? "—" : formatINR(inv.balance_due)}
                      </td>
                      <td className="px-3 py-2.5 pr-5"><InvoiceStatusBadge status={inv.display_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Link to="/customers" className="text-sm text-brand-600 hover:underline">← Back to customers</Link>
      </div>
      <ConfirmDialog
        open={confirm}
        title="Archive customer?"
        message="Archived customers are hidden from lists and cannot be used on new invoices. Existing records are kept, and you can unarchive at any time."
        confirmLabel="Archive"
        loading={busy}
        onConfirm={() => setArchived(true)}
        onCancel={() => setConfirm(false)}
      />
    </>
  );
}