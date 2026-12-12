import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download } from "lucide-react";
import api from "../api";
import { Alert, Button, Card, Input, PageHeader, Spinner } from "../components/ui";
import { EmptyState } from "../components/list";
import { downloadBlob, formatDate, formatINR } from "../utils/format";
import { errorMessage } from "../utils/errors";

export default function ReportsPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [exporting, setExporting] = useState(false);

  const loadReport = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get("/reports/sales-register/", {
        params: { date_from: dateFrom || undefined, date_to: dateTo || undefined },
      });
      setReport(data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const exportCsv = async () => {
    setExporting(true);
    try {
      const res = await api.get("/reports/sales-register/", {
        params: { date_from: dateFrom || undefined, date_to: dateTo || undefined, format: "csv" },
        responseType: "blob",
      });
      downloadBlob(res.data, "sales-register.csv");
    } catch (err) {
      setError(errorMessage(err, "Could not export CSV."));
    } finally {
      setExporting(false);
    }
  };

  const summary = report?.summary || {
    taxable_total: "0.00", cgst_total: "0.00", sgst_total: "0.00", igst_total: "0.00",
    grand_total: "0.00", amount_paid: "0.00", balance_due: "0.00", expenses_total: "0.00",
  };
  const rows = report?.rows || [];

  return (
    <>
      <PageHeader
        title="Reports"
        subtitle="Sales register, GST totals, receivables, and CSV export."
        actions={
          <Button variant="secondary" loading={exporting} onClick={exportCsv}>
            <Download size={16} /> Export CSV
          </Button>
        }
      />

      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <Input type="date" aria-label="From date" className="!w-40" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          <Input type="date" aria-label="To date" className="!w-40" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        </div>

        {error && <Alert>{error}</Alert>}

        <div className="grid gap-3 sm:grid-cols-4 mb-6 text-sm">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <div className="text-slate-500">Taxable sales</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">{formatINR(summary.taxable_total)}</div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <div className="text-slate-500">CGST + SGST</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">
              {formatINR(Number(summary.cgst_total) + Number(summary.sgst_total))}
            </div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <div className="text-slate-500">IGST</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">{formatINR(summary.igst_total)}</div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <div className="text-slate-500">Recorded expenses</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">{formatINR(summary.expenses_total)}</div>
          </div>
        </div>

        {loading && !report ? (
          <Spinner />
        ) : rows.length === 0 ? (
          <EmptyState title="No issued invoices in this period" message="Finalize or send invoices to populate the sales register." />
        ) : (
          <div className="overflow-x-auto -mx-5 -mb-5">
            <table className="w-full text-sm">
              <thead className="text-left text-slate-500 border-y border-slate-100">
                <tr>
                  <th className="px-3 py-2.5 pl-5 font-medium">Invoice</th>
                  <th className="px-3 py-2.5 font-medium">Date</th>
                  <th className="px-3 py-2.5 font-medium">Customer</th>
                  <th className="px-3 py-2.5 font-medium text-right">Taxable</th>
                  <th className="px-3 py-2.5 font-medium text-right">GST</th>
                  <th className="px-3 py-2.5 font-medium text-right">Total</th>
                  <th className="px-3 py-2.5 pr-5 font-medium text-right">Balance</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                    <td className="px-3 py-2.5 pl-5">
                      <Link to={`/invoices/${r.id}`} className="font-medium text-brand-700 hover:underline">{r.number}</Link>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">{formatDate(r.invoice_date)}</td>
                    <td className="px-3 py-2.5">{r.customer}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">{formatINR(r.taxable_total)}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {formatINR(Number(r.cgst_total) + Number(r.sgst_total) + Number(r.igst_total))}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">{formatINR(r.grand_total)}</td>
                    <td className="px-3 py-2.5 pr-5 text-right tabular-nums">{formatINR(r.balance_due)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}