import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Download, Plus, Upload } from "lucide-react";
import api from "../../api";
import usePagedList from "../../hooks/usePagedList";
import { Alert, Button, Card, Input, PageHeader, Select, Spinner } from "../../components/ui";
import { EmptyState, Pagination, SearchBox, SortHeader, StatusBadge } from "../../components/list";
import { downloadBlob, formatINR, formatPercent } from "../../utils/format";
import { errorMessage } from "../../utils/errors";

export default function ProductsPage() {
  const navigate = useNavigate();
  const list = usePagedList("/products/", { status: "all" });
  const { data, loading, error, params } = list;
  const rows = data?.results || [];
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState(null);
  const filtered = !!(list.search || params.gst_rate || params.status !== "all");

  const exportCsv = async () => {
    setExporting(true);
    setExportError(null);
    try {
      const { ordering, status, gst_rate } = params;
      const res = await api.get("/products/export/", {
        params: { ordering, status, gst_rate, search: list.query.search },
        responseType: "blob",
      });
      downloadBlob(res.data, "products.csv");
    } catch (err) {
      setExportError(errorMessage(err, "Export failed."));
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Products & services"
        subtitle="Your catalogue of items for invoices."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => navigate("/products/import")}><Upload size={16} /> Import CSV</Button>
            <Button variant="secondary" onClick={exportCsv} loading={exporting}><Download size={16} /> Export</Button>
            <Button onClick={() => navigate("/products/new")}><Plus size={16} /> Add product</Button>
          </div>
        }
      />
      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="flex-1 min-w-[12rem]">
            <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search name, code, HSN…" />
          </div>
          <Select aria-label="Status" className="!w-36" value={params.status} onChange={(e) => list.setFilter("status", e.target.value)}>
            <option value="all">All</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </Select>
          <Input aria-label="GST rate filter" type="number" min={0} max={100} step="0.01" placeholder="GST %" className="!w-28"
            value={params.gst_rate ?? ""} onChange={(e) => list.setFilter("gst_rate", e.target.value || undefined)} />
        </div>
        {(error || exportError) && <Alert>{error || exportError}</Alert>}
        {loading && !data ? <Spinner /> : rows.length === 0 && !error ? (
          <EmptyState
            title={filtered ? "No products match your filters" : "No products yet"}
            message={filtered ? "Try a different search or filter." : "Add products one by one, or import them from a CSV file."}
            action={!filtered && (
              <div className="flex justify-center gap-2">
                <Button onClick={() => navigate("/products/new")}><Plus size={16} /> Add product</Button>
                <Button variant="secondary" onClick={() => navigate("/products/import")}><Upload size={16} /> Import CSV</Button>
              </div>
            )}
          />
        ) : (
          <div className={`-mx-5 -mb-5 ${loading ? "opacity-60" : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <SortHeader field="item_code" ordering={params.ordering} onSort={list.toggleSort} className="pl-5">Code</SortHeader>
                    <SortHeader field="name" ordering={params.ordering} onSort={list.toggleSort}>Name</SortHeader>
                    <th scope="col" className="px-3 py-3 font-medium">HSN/SAC</th>
                    <th scope="col" className="px-3 py-3 font-medium">Unit</th>
                    <SortHeader field="selling_price" ordering={params.ordering} onSort={list.toggleSort} className="text-right">Price</SortHeader>
                    <SortHeader field="gst_rate" ordering={params.ordering} onSort={list.toggleSort}>GST</SortHeader>
                    <th scope="col" className="px-3 py-3 pr-5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((p) => (
                    <tr key={p.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-3 pl-5 font-mono text-xs">{p.item_code || "—"}</td>
                      <td className="px-3 py-3"><Link to={`/products/${p.id}/edit`} className="font-medium text-brand-700 hover:underline">{p.name}</Link></td>
                      <td className="px-3 py-3">{p.hsn_sac || "—"}</td>
                      <td className="px-3 py-3">{p.unit}</td>
                      <td className="px-3 py-3 text-right tabular-nums">{formatINR(p.selling_price)}</td>
                      <td className="px-3 py-3">{formatPercent(p.gst_rate)}</td>
                      <td className="px-3 py-3 pr-5"><StatusBadge active={p.is_active} /></td>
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
