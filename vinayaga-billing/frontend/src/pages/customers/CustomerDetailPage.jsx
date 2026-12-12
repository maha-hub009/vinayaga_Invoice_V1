import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Pencil } from "lucide-react";
import api from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { useCompany } from "../../auth/CompanyContext";
import { Alert, Button, Card, ConfirmDialog, PageHeader, Spinner } from "../../components/ui";
import { StatusBadge } from "../../components/list";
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
  const [error, setError] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get(`/customers/${id}/`).then(({ data }) => setCustomer(data)).catch((err) => setError(errorMessage(err)));
  }, [id]);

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
          <div className="flex gap-2">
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
        <Card title="Invoices and payments">
          <p className="text-sm text-slate-500">
            Invoice history, payment history and the outstanding balance will appear here once invoicing and payments are added.
          </p>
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
