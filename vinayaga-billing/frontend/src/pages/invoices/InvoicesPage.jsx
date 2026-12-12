import { Link, useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import usePagedList from "../../hooks/usePagedList";
import { Alert, Button, Card, Input, PageHeader, Select, Spinner } from "../../components/ui";
import { EmptyState, Pagination, SearchBox, SortHeader } from "../../components/list";
import InvoiceStatusBadge, { STATUS_OPTIONS } from "../../components/InvoiceStatusBadge";
import { formatDate, formatINR } from "../../utils/format";

export default function InvoicesPage() {
  const navigate = useNavigate();
  const list = usePagedList("/invoices/", { ordering: "-invoice_date" });
  const { data, loading, error, params } = list;
  const rows = data?.results || [];
  const filtered = !!(list.search || params.status || params.date_from || params.date_to);

  return (
    <>
      <PageHeader
        title="Invoices"
        subtitle="Create, issue and track invoices."
        actions={<Button onClick={() => navigate("/invoices/new")}><Plus size={16} /> New invoice</Button>}
      />
      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="flex-1 min-w-[12rem]">
            <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search number, customer, PO…" />
          </div>
          <Select aria-label="Status" className="!w-40" value={params.status || ""} onChange={(e) => list.setFilter("status", e.target.value || undefined)}>
            <option value="">All statuses</option>
            {STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </Select>
          <Input aria-label="From date" type="date" className="!w-40" value={params.date_from || ""} onChange={(e) => list.setFilter("date_from", e.target.value || undefined)} />
          <Input aria-label="To date" type="date" className="!w-40" value={params.date_to || ""} onChange={(e) => list.setFilter("date_to", e.target.value || undefined)} />
        </div>
        {error && <Alert>{error}</Alert>}
        {loading && !data ? <Spinner /> : rows.length === 0 && !error ? (
          <EmptyState
            title={filtered ? "No invoices match your filters" : "No invoices yet"}
            message={filtered ? "Try a different search or filter." : "Create your first invoice. Add a customer and some products first if you haven't."}
            action={!filtered && <Button onClick={() => navigate("/invoices/new")}><Plus size={16} /> New invoice</Button>}
          />
        ) : (
          <div className={`-mx-5 -mb-5 ${loading ? "opacity-60" : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <SortHeader field="number" ordering={params.ordering} onSort={list.toggleSort} className="pl-5">Invoice</SortHeader>
                    <th scope="col" className="px-3 py-3 font-medium">Customer</th>
                    <SortHeader field="invoice_date" ordering={params.ordering} onSort={list.toggleSort}>Date</SortHeader>
                    <SortHeader field="due_date" ordering={params.ordering} onSort={list.toggleSort}>Due</SortHeader>
                    <SortHeader field="grand_total" ordering={params.ordering} onSort={list.toggleSort} className="text-right">Total</SortHeader>
                    <th scope="col" className="px-3 py-3 font-medium text-right">Balance</th>
                    <th scope="col" className="px-3 py-3 pr-5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((inv) => (
                    <tr key={inv.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-3 pl-5">
                        <Link to={`/invoices/${inv.id}`} className="font-medium text-brand-700 hover:underline">
                          {inv.number || `Draft #${inv.id}`}
                        </Link>
                      </td>
                      <td className="px-3 py-3">{inv.bill_to_name}</td>
                      <td className="px-3 py-3 whitespace-nowrap">{formatDate(inv.invoice_date)}</td>
                      <td className="px-3 py-3 whitespace-nowrap">{formatDate(inv.due_date)}</td>
                      <td className="px-3 py-3 text-right tabular-nums">{formatINR(inv.grand_total)}</td>
                      <td className="px-3 py-3 text-right tabular-nums">
                        {inv.status === "draft" || inv.status === "cancelled" ? "—" : formatINR(inv.balance_due)}
                      </td>
                      <td className="px-3 py-3 pr-5"><InvoiceStatusBadge status={inv.display_status} /></td>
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
