import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRightLeft, Plus } from "lucide-react";
import api from "../api";
import usePagedList from "../hooks/usePagedList";
import { Alert, Button, Card, Field, Input, PageHeader, Select, Spinner } from "../components/ui";
import { EmptyState, Pagination, SearchBox, SortHeader } from "../components/list";
import EntityPicker from "../components/EntityPicker";
import { useCompany } from "../auth/CompanyContext";
import { formatDate, formatINR, todayISO } from "../utils/format";
import { errorMessage } from "../utils/errors";

export default function EstimatesPage() {
  const navigate = useNavigate();
  const { company } = useCompany();
  const list = usePagedList("/estimates/", { ordering: "-estimate_date" });
  const { data, loading, error, params } = list;
  const rows = data?.results || [];

  const [creating, setCreating] = useState(false);
  const [customer, setCustomer] = useState(null);
  const [description, setDescription] = useState("");
  const [hsnSac, setHsnSac] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [unitPrice, setUnitPrice] = useState("");
  const [gstRate, setGstRate] = useState("18");
  const [formErr, setFormErr] = useState(null);
  const [busyId, setBusyId] = useState(null);

  const createEstimate = async (e) => {
    e.preventDefault();
    setFormErr(null);
    if (!customer) {
      setFormErr("Select a customer.");
      return;
    }
    try {
      await api.post("/estimates/", {
        customer: customer.id,
        place_of_supply: customer.state || company?.state || "Tamil Nadu",
        estimate_date: todayISO(),
        items: [
          {
            description,
            hsn_sac: hsnSac.trim(),
            unit: "Nos",
            quantity: String(quantity || "1"),
            unit_price: String(unitPrice || "0"),
            gst_rate: String(gstRate || "0"),
          },
        ],
      });
      setCreating(false);
      setCustomer(null);
      setDescription("");
      setHsnSac("");
      setUnitPrice("");
      list.reload();
    } catch (err) {
      setFormErr(errorMessage(err));
    }
  };

  const convertToInvoice = async (estId) => {
    setBusyId(estId);
    setFormErr(null);
    try {
      const { data: inv } = await api.post(`/estimates/${estId}/convert-to-invoice/`);
      navigate(`/invoices/${inv.id}/edit`);
    } catch (err) {
      setFormErr(errorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <PageHeader
        title="Estimates"
        subtitle="Quotations and estimates with one-click conversion to draft invoices."
        actions={
          <Button onClick={() => setCreating((v) => !v)}>
            <Plus size={16} /> {creating ? "Close form" : "New estimate"}
          </Button>
        }
      />

      {formErr && <div className="mb-4"><Alert>{formErr}</Alert></div>}

      {creating && (
        <div className="mb-6">
          <Card title="Quick Estimate">
            <form onSubmit={createEstimate} className="grid gap-4 sm:grid-cols-2">
              <Field label="Customer" required>
                <EntityPicker
                  endpoint="/customers/"
                  params={{ status: "active" }}
                  value={customer}
                  onChange={setCustomer}
                  getLabel={(c) => c.name}
                  getSub={(c) => c.state}
                />
              </Field>
              <Field label="Item description" required>
                <Input value={description} onChange={(e) => setDescription(e.target.value)} required />
              </Field>
              <Field label="HSN / SAC">
                <Input value={hsnSac} onChange={(e) => setHsnSac(e.target.value)} maxLength={8} />
              </Field>
              <Field label="Quantity" required>
                <Input type="number" step="0.001" min="0.001" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
              </Field>
              <Field label="Rate (₹)" required>
                <Input type="number" step="0.01" min="0" value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} required />
              </Field>
              <Field label="GST %" required>
                <Input type="number" step="0.01" min="0" max="100" value={gstRate} onChange={(e) => setGstRate(e.target.value)} required />
              </Field>
              <div className="sm:col-span-2 flex gap-2">
                <Button type="submit">Save estimate</Button>
                <Button type="button" variant="secondary" onClick={() => setCreating(false)}>Cancel</Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="flex-1 min-w-[12rem]">
            <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search estimate #, customer…" />
          </div>
          <Select
            aria-label="Status"
            className="!w-40"
            value={params.status || ""}
            onChange={(e) => list.setFilter("status", e.target.value || undefined)}
          >
            <option value="">All statuses</option>
            <option value="draft">Draft</option>
            <option value="sent">Sent</option>
            <option value="accepted">Accepted</option>
            <option value="declined">Declined</option>
            <option value="converted">Converted</option>
          </Select>
        </div>

        {error && <Alert>{error}</Alert>}
        {loading && !data ? (
          <Spinner />
        ) : rows.length === 0 && !error ? (
          <EmptyState title="No estimates yet" message="Create an estimate to quote customers before invoicing." />
        ) : (
          <div className={`-mx-5 -mb-5 ${loading ? "opacity-60" : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <th className="px-3 py-3 pl-5 font-medium">Estimate #</th>
                    <th className="px-3 py-3 font-medium">Customer</th>
                    <SortHeader field="estimate_date" ordering={params.ordering} onSort={list.toggleSort}>Date</SortHeader>
                    <SortHeader field="grand_total" ordering={params.ordering} onSort={list.toggleSort} className="text-right">Total</SortHeader>
                    <th className="px-3 py-3 font-medium">Status</th>
                    <th className="px-3 py-3 pr-5 font-medium text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((est) => (
                    <tr key={est.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-3 pl-5 font-mono text-xs font-medium">{est.number}</td>
                      <td className="px-3 py-3">{est.bill_to_name}</td>
                      <td className="px-3 py-3 whitespace-nowrap">{formatDate(est.estimate_date)}</td>
                      <td className="px-3 py-3 text-right tabular-nums">{formatINR(est.grand_total)}</td>
                      <td className="px-3 py-3 capitalize">{est.status}</td>
                      <td className="px-3 py-3 pr-5 text-right">
                        {est.status !== "converted" ? (
                          <Button
                            type="button"
                            variant="secondary"
                            loading={busyId === est.id}
                            onClick={() => convertToInvoice(est.id)}
                            className="!px-2.5 !py-1 text-xs"
                          >
                            <ArrowRightLeft size={14} /> To Invoice
                          </Button>
                        ) : (
                          <span className="text-xs text-slate-400">Converted</span>
                        )}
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