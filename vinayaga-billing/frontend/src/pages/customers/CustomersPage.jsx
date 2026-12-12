import { Link, useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import usePagedList from "../../hooks/usePagedList";
import { Alert, Button, Card, PageHeader, Select, Spinner } from "../../components/ui";
import { EmptyState, Pagination, SearchBox, SortHeader, StatusBadge } from "../../components/list";
import { STATES } from "../../utils/constants";

export default function CustomersPage() {
  const navigate = useNavigate();
  const list = usePagedList("/customers/", { status: "active" });
  const { data, loading, error, params } = list;
  const rows = data?.results || [];
  const filtered = !!(list.search || params.state || params.status !== "active");

  return (
    <>
      <PageHeader
        title="Customers"
        subtitle="Businesses you invoice."
        actions={<Button onClick={() => navigate("/customers/new")}><Plus size={16} /> Add customer</Button>}
      />
      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="flex-1 min-w-[12rem]">
            <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search name, GSTIN, phone, email…" />
          </div>
          <Select aria-label="Status" className="!w-36" value={params.status} onChange={(e) => list.setFilter("status", e.target.value)}>
            <option value="active">Active</option>
            <option value="archived">Archived</option>
            <option value="all">All</option>
          </Select>
          <Select aria-label="State" className="!w-48" value={params.state || ""} onChange={(e) => list.setFilter("state", e.target.value || undefined)}>
            <option value="">All states</option>
            {STATES.map((s) => <option key={s}>{s}</option>)}
          </Select>
        </div>
        {error && <Alert>{error}</Alert>}
        {loading && !data ? <Spinner /> : rows.length === 0 && !error ? (
          <EmptyState
            title={filtered ? "No customers match your filters" : "No customers yet"}
            message={filtered ? "Try a different search or filter." : "Add your first customer to start creating invoices."}
            action={!filtered && <Button onClick={() => navigate("/customers/new")}><Plus size={16} /> Add customer</Button>}
          />
        ) : (
          <div className={`-mx-5 -mb-5 ${loading ? "opacity-60" : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <SortHeader field="name" ordering={params.ordering} onSort={list.toggleSort} className="pl-5">Customer</SortHeader>
                    <th scope="col" className="px-3 py-3 font-medium">GSTIN</th>
                    <SortHeader field="state" ordering={params.ordering} onSort={list.toggleSort}>State</SortHeader>
                    <th scope="col" className="px-3 py-3 font-medium">Phone</th>
                    <th scope="col" className="px-3 py-3 pr-5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((c) => (
                    <tr key={c.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-3 pl-5">
                        <Link to={`/customers/${c.id}`} className="font-medium text-brand-700 hover:underline">{c.name}</Link>
                        {c.contact_person && <div className="text-xs text-slate-500">{c.contact_person}</div>}
                      </td>
                      <td className="px-3 py-3 font-mono text-xs">{c.gstin || "—"}</td>
                      <td className="px-3 py-3">{c.state}</td>
                      <td className="px-3 py-3">{c.phone || "—"}</td>
                      <td className="px-3 py-3 pr-5"><StatusBadge active={!c.is_archived} inactiveLabel="Archived" /></td>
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
