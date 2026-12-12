import { useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import api from "../api";
import usePagedList from "../hooks/usePagedList";
import { Alert, Button, Card, Field, Input, PageHeader, Spinner, Textarea } from "../components/ui";
import { EmptyState, Pagination, SearchBox, SortHeader } from "../components/list";
import { formatDate, formatINR, todayISO } from "../utils/format";
import { errorMessage } from "../utils/errors";

export default function CreditNotesPage() {
  const list = usePagedList("/credit-notes/", { ordering: "-credit_date" });
  const { data, loading, error, params } = list;
  const rows = data?.results || [];

  const [openForm, setOpenForm] = useState(false);
  const [invoiceId, setInvoiceId] = useState("");
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [formErr, setFormErr] = useState(null);

  const createNote = async (e) => {
    e.preventDefault();
    setFormErr(null);
    try {
      await api.post("/credit-notes/", {
        invoice: Number(invoiceId),
        credit_date: todayISO(),
        amount: String(amount),
        reason,
      });
      setOpenForm(false);
      setInvoiceId("");
      setAmount("");
      setReason("");
      list.reload();
    } catch (err) {
      setFormErr(errorMessage(err));
    }
  };

  return (
    <>
      <PageHeader
        title="Credit Notes"
        subtitle="Credit adjustments issued against finalized or sent invoices."
        actions={
          <Button onClick={() => setOpenForm((v) => !v)}>
            <Plus size={16} /> {openForm ? "Close" : "Issue credit note"}
          </Button>
        }
      />
      {formErr && <div className="mb-4"><Alert>{formErr}</Alert></div>}
      {openForm && (
        <div className="mb-6">
          <Card title="Issue Credit Note">
            <form onSubmit={createNote} className="grid gap-4 sm:grid-cols-2">
              <Field label="Invoice ID" required hint="Enter the numeric ID of a finalized/sent invoice.">
                <Input type="number" min="1" value={invoiceId} onChange={(e) => setInvoiceId(e.target.value)} required />
              </Field>
              <Field label="Credit amount (₹)" required>
                <Input type="number" step="0.01" min="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required />
              </Field>
              <div className="sm:col-span-2">
                <Field label="Reason" required>
                  <Textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} required />
                </Field>
              </div>
              <div className="sm:col-span-2 flex gap-2">
                <Button type="submit">Issue credit note</Button>
                <Button type="button" variant="secondary" onClick={() => setOpenForm(false)}>Cancel</Button>
              </div>
            </form>
          </Card>
        </div>
      )}
      <Card>
        <div className="mb-4">
          <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search credit note #, invoice #, customer…" />
        </div>
        {error && <Alert>{error}</Alert>}
        {loading && !data ? (
          <Spinner />
        ) : rows.length === 0 && !error ? (
          <EmptyState title="No credit notes yet" message="Issued credit notes will appear here." />
        ) : (
          <div className={`-mx-5 -mb-5 ${loading ? "opacity-60" : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <th className="px-3 py-3 pl-5 font-medium">Credit Note #</th>
                    <th className="px-3 py-3 font-medium">Invoice</th>
                    <th className="px-3 py-3 font-medium">Customer</th>
                    <SortHeader field="credit_date" ordering={params.ordering} onSort={list.toggleSort}>Date</SortHeader>
                    <th className="px-3 py-3 font-medium">Reason</th>
                    <SortHeader field="amount" ordering={params.ordering} onSort={list.toggleSort} className="text-right">Amount</SortHeader>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((cn) => (
                    <tr key={cn.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-3 pl-5 font-mono text-xs font-medium">{cn.number}</td>
                      <td className="px-3 py-3">
                        <Link to={`/invoices/${cn.invoice}`} className="font-medium text-brand-700 hover:underline">
                          {cn.invoice_number || `Invoice #${cn.invoice}`}
                        </Link>
                      </td>
                      <td className="px-3 py-3">{cn.customer_name}</td>
                      <td className="px-3 py-3 whitespace-nowrap">{formatDate(cn.credit_date)}</td>
                      <td className="px-3 py-3 text-slate-600">{cn.reason}</td>
                      <td className="px-3 py-3 pr-5 text-right font-medium tabular-nums">{formatINR(cn.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination count={data?.count} page={params.page} onPage={list.setPage} />
          </div>
        )}
      </Card>
    </>
  );
}