import { useState } from "react";
import { Plus } from "lucide-react";
import api from "../api";
import usePagedList from "../hooks/usePagedList";
import { Alert, Button, Card, Field, Input, PageHeader, Select, Spinner } from "../components/ui";
import { EmptyState, Pagination, SearchBox, SortHeader } from "../components/list";
import { formatDate, formatINR, todayISO } from "../utils/format";
import { errorMessage } from "../utils/errors";

const CATEGORIES = [
  { value: "raw_material", label: "Raw Material" },
  { value: "machining", label: "Machining / Job Work" },
  { value: "freight", label: "Freight & Transport" },
  { value: "utilities", label: "Utilities & Power" },
  { value: "rent", label: "Rent & Maintenance" },
  { value: "office", label: "Office & Admin" },
  { value: "other", label: "Other" },
];

export default function ExpensesPage() {
  const list = usePagedList("/expenses/", { ordering: "-expense_date" });
  const { data, loading, error, params } = list;
  const rows = data?.results || [];

  const [openForm, setOpenForm] = useState(false);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("raw_material");
  const [vendorName, setVendorName] = useState("");
  const [taxableAmount, setTaxableAmount] = useState("");
  const [gstAmount, setGstAmount] = useState("0");
  const [formErr, setFormErr] = useState(null);

  const createExpense = async (e) => {
    e.preventDefault();
    setFormErr(null);
    try {
      await api.post("/expenses/", {
        title,
        category,
        expense_date: todayISO(),
        vendor_name: vendorName.trim(),
        taxable_amount: String(taxableAmount),
        gst_amount: String(gstAmount || "0"),
      });
      setOpenForm(false);
      setTitle("");
      setVendorName("");
      setTaxableAmount("");
      setGstAmount("0");
      list.reload();
    } catch (err) {
      setFormErr(errorMessage(err));
    }
  };

  return (
    <>
      <PageHeader
        title="Expenses"
        subtitle="Track materials, job work, freight, and shop expenses."
        actions={
          <Button onClick={() => setOpenForm((v) => !v)}>
            <Plus size={16} /> {openForm ? "Close" : "Add expense"}
          </Button>
        }
      />
      {formErr && <div className="mb-4"><Alert>{formErr}</Alert></div>}
      {openForm && (
        <div className="mb-6">
          <Card title="Record Expense">
            <form onSubmit={createExpense} className="grid gap-4 sm:grid-cols-2">
              <Field label="Title" required>
                <Input value={title} onChange={(e) => setTitle(e.target.value)} required />
              </Field>
              <Field label="Category" required>
                <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                  {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
                </Select>
              </Field>
              <Field label="Vendor">
                <Input value={vendorName} onChange={(e) => setVendorName(e.target.value)} />
              </Field>
              <Field label="Taxable amount (₹)" required>
                <Input type="number" step="0.01" min="0.01" value={taxableAmount} onChange={(e) => setTaxableAmount(e.target.value)} required />
              </Field>
              <Field label="GST amount (₹)">
                <Input type="number" step="0.01" min="0" value={gstAmount} onChange={(e) => setGstAmount(e.target.value)} />
              </Field>
              <div className="sm:col-span-2 flex gap-2">
                <Button type="submit">Save expense</Button>
                <Button type="button" variant="secondary" onClick={() => setOpenForm(false)}>Cancel</Button>
              </div>
            </form>
          </Card>
        </div>
      )}
      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="flex-1 min-w-[12rem]">
            <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search title, vendor, reference…" />
          </div>
          <Select
            aria-label="Category"
            className="!w-48"
            value={params.category || ""}
            onChange={(e) => list.setFilter("category", e.target.value || undefined)}
          >
            <option value="">All categories</option>
            {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </Select>
        </div>
        {error && <Alert>{error}</Alert>}
        {loading && !data ? (
          <Spinner />
        ) : rows.length === 0 && !error ? (
          <EmptyState title="No expenses recorded yet" message="Add expenses to monitor outgoing costs alongside sales." />
        ) : (
          <div className={`-mx-5 -mb-5 ${loading ? "opacity-60" : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-y border-slate-100">
                  <tr>
                    <th className="px-3 py-3 pl-5 font-medium">Expense</th>
                    <th className="px-3 py-3 font-medium">Category</th>
                    <SortHeader field="expense_date" ordering={params.ordering} onSort={list.toggleSort}>Date</SortHeader>
                    <th className="px-3 py-3 font-medium">Vendor</th>
                    <SortHeader field="total_amount" ordering={params.ordering} onSort={list.toggleSort} className="text-right">Total</SortHeader>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((exp) => (
                    <tr key={exp.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50">
                      <td className="px-3 py-3 pl-5 font-medium">{exp.title}</td>
                      <td className="px-3 py-3">{exp.category_display}</td>
                      <td className="px-3 py-3 whitespace-nowrap">{formatDate(exp.expense_date)}</td>
                      <td className="px-3 py-3 text-slate-600">{exp.vendor_name || "—"}</td>
                      <td className="px-3 py-3 pr-5 text-right font-medium tabular-nums">{formatINR(exp.total_amount)}</td>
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