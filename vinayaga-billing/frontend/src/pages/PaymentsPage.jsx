import { useState } from "react";
import { Link } from "react-router-dom";
import { Download } from "lucide-react";
import api from "../api";
import usePagedList from "../hooks/usePagedList";
import { Alert, Button, Card, Input, PageHeader, Select, Spinner } from "../components/ui";
import { EmptyState, Pagination, SearchBox, SortHeader } from "../components/list";
import { downloadBlob, formatDate, formatINR } from "../utils/format";
import { errorMessage } from "../utils/errors";

const METHODS = [
  { value: "bank_transfer", label: "Bank Transfer" },
  { value: "upi", label: "UPI" },
  { value: "cash", label: "Cash" },
  { value: "cheque", label: "Cheque" },
  { value: "other", label: "Other" },
];

export default function PaymentsPage() {
  const list = usePagedList("/payments/", { ordering: "-payment_date" });
  const { data, loading, error, params } = list;
  const rows = data?.results || [];
  const [dlId, setDlId] = useState(null);
  const [dlError, setDlError] = useState(null);

  const filtered = !!(list.search || params.method || params.date_from || params.date_to);

  const downloadReceipt = async (payment) => {
    setDlId(payment.id);
    setDlError(null);
    try {
      const res = await api.get(`/payments/${payment.id}/receipt-pdf/`, { responseType: "blob" });
      downloadBlob(res.data, `Receipt-${payment.receipt_number}.pdf`);
    } catch (err) {
      setDlError(errorMessage(err, "Could not download receipt PDF."));
    } finally {
      setDlId(null);
    }
  };

  return (
    <>
      <PageHeader
        title="Payments"
        subtitle="Recorded invoice payments and downloadable receipts."
      />
      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="flex-1 min-w-[12rem]">
            <SearchBox
              value={list.search}
              onChange={list.setSearch}
              placeholder="Search receipt #, invoice #, customer, reference…"
            />
          </div>
          <Select
            aria-label="Payment method"
            className="!w-44"
            value={params.method || ""}
            onChange={(e) => list.setFilter("method", e.target.value || undefined)}
          >
            <option value="">All methods</option>
            {METHODS.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </Select>
          <Input
            aria-label="From date"
            type="date"
            className="!w-40"
            value={params.date_from || ""}
            onChange={(e) => list.setFilter("date_from", e.target.value || undefined)}
          />
          <Input
            aria-label="To date"
            type="date"
            className="!w-40"
            value={params.date_to || ""}
            onChange={(e) => list.setFilter("date_to", e.target.value || undefined)}
          />
        </div>

        {(error || dlError) && <Alert>{error || dlError}</Alert>}

        {loading && !data ? (
          <Spinner />
        ) : rows.length === 0 && !error ? (
          <EmptyState
            title={filtered ? "No payments match your filters" : "No payments recorded yet"}
            message={
              filtered
                ? "Try clearing or adjusting your search and filters."
                : "Open a finalized or sent invoice to record a full or partial payment."
            }
          />
        ) : (
          <div className={`-mx-5 -mb-5 ${loading ? "opacity-60" : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <SortHeader field="receipt_number" ordering={params.ordering} onSort={list.toggleSort} className="pl-5">
                      Receipt #
                    </SortHeader>
                    <SortHeader field="payment_date" ordering={params.ordering} onSort={list.toggleSort}>
                      Date
                    </SortHeader>
                    <th scope="col" className="px-3 py-3 font-medium">Invoice</th>
                    <th scope="col" className="px-3 py-3 font-medium">Customer</th>
                    <th scope="col" className="px-3 py-3 font-medium">Method</th>
                    <th scope="col" className="px-3 py-3 font-medium">Reference</th>
                    <SortHeader field="amount" ordering={params.ordering} onSort={list.toggleSort} className="text-right">
                      Amount
                    </SortHeader>
                    <th scope="col" className="px-3 py-3 pr-5 font-medium text-right">Receipt</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((p) => (
                    <tr key={p.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-3 pl-5 font-mono text-xs font-medium">{p.receipt_number}</td>
                      <td className="px-3 py-3 whitespace-nowrap">{formatDate(p.payment_date)}</td>
                      <td className="px-3 py-3">
                        <Link to={`/invoices/${p.invoice}`} className="font-medium text-brand-700 hover:underline">
                          {p.invoice_number || `Draft #${p.invoice}`}
                        </Link>
                      </td>
                      <td className="px-3 py-3">{p.customer_name}</td>
                      <td className="px-3 py-3">{p.method_display}</td>
                      <td className="px-3 py-3 text-xs text-slate-600">{p.reference_number || "—"}</td>
                      <td className="px-3 py-3 text-right font-medium tabular-nums">{formatINR(p.amount)}</td>
                      <td className="px-3 py-3 pr-5 text-right">
                        <Button
                          type="button"
                          variant="secondary"
                          loading={dlId === p.id}
                          onClick={() => downloadReceipt(p)}
                          className="!px-2.5 !py-1.5 text-xs"
                        >
                          <Download size={14} /> PDF
                        </Button>
                      </td>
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