import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import { ChevronDown, ChevronUp, Plus, Settings, X } from "lucide-react";
import api from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { useCompany } from "../../auth/CompanyContext";
import { Alert, Button, ConfirmDialog, Input, Select, Spinner, Textarea } from "../../components/ui";
import { Pagination, SearchBox } from "../../components/list";
import EntityPicker from "../../components/EntityPicker";
import usePagedList from "../../hooks/usePagedList";
import { STATES } from "../../utils/constants";
import { addDaysISO, formatINR, todayISO } from "../../utils/format";
import { applyFieldErrors, errorMessage } from "../../utils/errors";

const BLANK_ITEM = {
  product: "", item_code: "", hsn_sac: "", description: "", unit: "Nos",
  quantity: "1", unit_price: "", discount_type: "", discount_value: "", gst_rate: "",
};

const TERMS = [
  { value: "0", label: "Due on Receipt" },
  { value: "15", label: "Net 15" },
  { value: "30", label: "Net 30" },
  { value: "45", label: "Net 45" },
  { value: "60", label: "Net 60" },
  { value: "custom", label: "Custom" },
];
const optionForDays = (d) => (TERMS.some((t) => t.value === String(d)) ? String(d) : "custom");
const daysBetween = (a, b) => Math.round((new Date(`${b}T00:00:00`) - new Date(`${a}T00:00:00`)) / 86400000);
const num = (v) => (v === "" || v == null ? NaN : Number(v));
const DEFAULT_NOTE = "Thanks for your business.";

function FormRow({ label, required, htmlFor, hint, error, children }) {
  return (
    <div className="grid gap-1 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-4 py-2 items-start">
      <label htmlFor={htmlFor} className={`text-sm sm:pt-2 ${required ? "text-red-600" : "text-slate-700"}`}>
        {label}{required && "*"}
      </label>
      <div>
        {children}
        {hint && !error && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
        {error && <p role="alert" className="mt-1 text-xs text-red-600">{error.message || error}</p>}
      </div>
    </div>
  );
}

// Free-text item description that also suggests catalogue items while you type.
function ItemInput({ index, register, hasError, onPick }) {
  const reg = register(`items.${index}.description`, { required: "Enter an item description." });
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const run = useRef(0);

  useEffect(() => {
    if (!open) return undefined;
    const id = ++run.current;
    const t = setTimeout(async () => {
      try {
        const { data } = await api.get("/products/", { params: { status: "active", search: query || undefined, page_size: 8 } });
        if (id === run.current) setResults(data.results || []);
      } catch {
        if (id === run.current) setResults([]);
      }
    }, 250);
    return () => clearTimeout(t);
  }, [open, query]);

  return (
    <div className="relative" onBlur={() => setTimeout(() => setOpen(false), 150)}>
      <textarea
        {...reg}
        rows={1}
        aria-label={`Item details for line ${index + 1}`}
        aria-invalid={hasError}
        placeholder="Type or click to select an item."
        autoComplete="off"
        onFocus={() => setOpen(true)}
        onChange={(e) => { reg.onChange(e); setQuery(e.target.value); setOpen(true); }}
        onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}
        className={`w-full resize-none rounded-md border bg-white px-2 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-100 ${hasError ? "border-red-400" : "border-transparent hover:border-slate-300 focus:border-brand-500"}`}
      />
      {open && results.length > 0 && (
        <ul role="listbox" className="absolute z-20 mt-1 max-h-64 w-80 max-w-[80vw] overflow-auto rounded-lg border border-slate-200 bg-white shadow-lg">
          {results.map((p) => (
            <li key={p.id} role="option" aria-selected="false"
              onMouseDown={(e) => { e.preventDefault(); onPick(p); setOpen(false); }}
              className="cursor-pointer px-3 py-2 text-sm hover:bg-brand-50">
              <div className="font-medium">{p.name}</div>
              <div className="text-xs text-slate-500">{p.item_code || "no code"} · {formatINR(p.selling_price)} · GST {p.gst_rate}%</div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function BulkProductSelector({ onAdd, onCancel }) {
  const list = usePagedList("/products/", { status: "active" });
  const [selected, setSelected] = useState({});
  const products = list.data?.results || [];
  const selectedProducts = Object.values(selected);
  const allCurrentPageSelected = products.length > 0 && products.every((product) => selected[product.id]);
  const hasInvalidQuantity = selectedProducts.some((product) => !Number.isFinite(Number(product.quantity)) || Number(product.quantity) <= 0);

  const toggleProduct = (product) => {
    setSelected((current) => {
      const next = { ...current };
      if (next[product.id]) delete next[product.id];
      else next[product.id] = { ...product, quantity: "1" };
      return next;
    });
  };

  const updateProductQuantity = (productId, quantity) => {
    setSelected((current) => ({
      ...current,
      [productId]: { ...current[productId], quantity },
    }));
  };

  const toggleCurrentPage = () => {
    setSelected((current) => {
      const next = { ...current };
      if (products.every((product) => next[product.id])) {
        products.forEach((product) => delete next[product.id]);
      } else {
        products.forEach((product) => {
          if (!next[product.id]) next[product.id] = { ...product, quantity: "1" };
        });
      }
      return next;
    });
  };

  return (
    <section aria-label="Add products in bulk" className="mt-3 rounded-lg border border-slate-200 bg-white p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-medium">Select products</h3>
          <p className="text-xs text-slate-500">Choose multiple active catalogue products to add as invoice lines.</p>
        </div>
        <div className="w-full sm:w-72">
          <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search products…" />
        </div>
      </div>

      {list.error && <Alert>{list.error}</Alert>}
      {list.loading && !list.data ? <Spinner label="Loading products…" /> : (
        <>
          {products.length > 0 ? (
            <div className={`overflow-hidden rounded-md border border-slate-100 ${list.loading ? "opacity-60" : ""}`}>
              <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-3 py-2">
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={allCurrentPageSelected} onChange={toggleCurrentPage} />
                  Select this page
                </label>
                <span className="text-xs text-slate-500">{selectedProducts.length} selected</span>
              </div>
              <ul className="max-h-64 divide-y divide-slate-100 overflow-y-auto">
                {products.map((product) => (
                  <li key={product.id} className="flex items-center gap-3 px-3 py-2 hover:bg-brand-50">
                    <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3">
                      <input
                        type="checkbox"
                        checked={!!selected[product.id]}
                        onChange={() => toggleProduct(product)}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium">{product.name}</span>
                        <span className="block text-xs text-slate-500">
                          {[product.item_code, formatINR(product.selling_price), `GST ${product.gst_rate}%`].filter(Boolean).join(" · ")}
                        </span>
                      </span>
                    </label>
                    {selected[product.id] && (
                      <label className="flex shrink-0 items-center gap-2 text-xs text-slate-600">
                        Qty
                        <input
                          aria-label={`Quantity for ${product.name}`}
                          type="number"
                          min="0.001"
                          step="0.001"
                          inputMode="decimal"
                          value={selected[product.id].quantity}
                          onChange={(event) => updateProductQuantity(product.id, event.target.value)}
                          className="w-20 rounded-md border border-slate-200 px-2 py-1 text-right text-sm tabular-nums focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
                        />
                      </label>
                    )}
                  </li>
                ))}
              </ul>
              <Pagination count={list.data.count} page={list.params.page} onPage={list.setPage} />
            </div>
          ) : (
            <p className="py-4 text-center text-sm text-slate-500">
              {list.error ? "Could not load products." : "No active products found."}
            </p>
          )}
        </>
      )}

      <div className="mt-3 flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        <Button type="button" disabled={selectedProducts.length === 0 || hasInvalidQuantity} onClick={() => onAdd(selectedProducts)}>
          Add {selectedProducts.length} product{selectedProducts.length === 1 ? "" : "s"}
        </Button>
      </div>
    </section>
  );
}

function SummaryRows({ preview }) {
  const row = (label, value, strong) => (
    <div className={`flex justify-between ${strong ? "font-semibold pt-1.5 mt-1 border-t border-slate-200" : "text-slate-600"}`}>
      <span>{label}</span><span className="tabular-nums">{formatINR(value)}</span>
    </div>
  );
  return (
    <div className="space-y-1 text-sm py-2">
      {row("Subtotal", preview.subtotal)}
      {Number(preview.total_discount) > 0 && row("Discount", `-${preview.total_discount}`)}
      {row("Taxable amount", preview.taxable_total)}
      {preview.is_intra_state ? <>{row("CGST", preview.cgst_total)}{row("SGST", preview.sgst_total)}</> : row("IGST", preview.igst_total)}
      {Number(preview.round_off) !== 0 && row("Round off", preview.round_off)}
    </div>
  );
}

function InvoiceForm({ company }) {
  const { id } = useParams();
  const editing = !!id;
  const navigate = useNavigate();
  const { user } = useAuth();
  const [customer, setCustomer] = useState(null);
  const [loading, setLoading] = useState(editing);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [confirmFinalize, setConfirmFinalize] = useState(false);
  const [preview, setPreview] = useState(null);
  const [previewError, setPreviewError] = useState(null);
  const [showSummary, setShowSummary] = useState(false);
  const [showBulkProductSelector, setShowBulkProductSelector] = useState(false);
  const [numberPreview, setNumberPreview] = useState("");
  const previewRun = useRef(0);

  const defaultDays = company.default_payment_terms_days;
  const {
    register, handleSubmit, control, reset, setValue, getValues, setError: setFieldError,
    formState: { errors },
  } = useForm({
    defaultValues: {
      place_of_supply: company.state, invoice_date: todayISO(), terms_option: optionForDays(defaultDays),
      due_date: addDaysISO(todayISO(), defaultDays), delivery_challan_reference: "",
      notes: DEFAULT_NOTE, terms: company.terms_and_conditions || "", items: [{ ...BLANK_ITEM }],
    },
  });
  const { fields, append, remove, replace } = useFieldArray({ control, name: "items" });
  const items = useWatch({ control, name: "items" });
  const placeOfSupply = useWatch({ control, name: "place_of_supply" });

  useEffect(() => {
    api.get("/company/settings/").then(({ data }) => setNumberPreview(data.preview)).catch(() => {});
  }, []);

  useEffect(() => {
    if (!editing) return;
    api.get(`/invoices/${id}/`)
      .then(({ data }) => {
        if (data.status !== "draft") { navigate(`/invoices/${id}`, { replace: true }); return; }
        setCustomer({ id: data.customer, name: data.bill_to_name, state: data.bill_to_state });
        reset({
          place_of_supply: data.place_of_supply, invoice_date: data.invoice_date, due_date: data.due_date,
          terms_option: optionForDays(daysBetween(data.invoice_date, data.due_date)),
          delivery_challan_reference: data.delivery_challan_reference,
          notes: data.notes, terms: data.terms,
          items: data.items.map((i) => ({
            product: i.product ?? "", item_code: i.item_code, hsn_sac: i.hsn_sac, description: i.description,
            unit: i.unit, quantity: i.quantity, unit_price: i.unit_price, discount_type: i.discount_type,
            discount_value: i.discount_type ? i.discount_value : "", gst_rate: i.gst_rate,
          })),
        });
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [editing, id, navigate, reset]);

  // Live totals, always calculated by the server so they match what gets saved.
  useEffect(() => {
    const rows = items || [];
    const complete = rows.length > 0 && rows.every((r) => r && num(r.quantity) > 0 && !Number.isNaN(num(r.unit_price)) && !Number.isNaN(num(r.gst_rate)));
    if (!complete) { setPreview(null); setPreviewError(null); return undefined; }
    const run = ++previewRun.current;
    const t = setTimeout(async () => {
      try {
        const { data } = await api.post("/invoices/preview/", {
          place_of_supply: placeOfSupply,
          items: rows.map((r) => ({
            quantity: String(r.quantity), unit_price: String(r.unit_price), gst_rate: String(r.gst_rate),
            discount_type: r.discount_type || "", discount_value: r.discount_type ? String(r.discount_value || 0) : "0",
          })),
        });
        if (run === previewRun.current) { setPreview(data); setPreviewError(null); }
      } catch (err) {
        if (run === previewRun.current) { setPreview(null); setPreviewError(errorMessage(err)); }
      }
    }, 400);
    return () => clearTimeout(t);
  }, [items, placeOfSupply]);

  const setDueFromDays = (days) => setValue("due_date", addDaysISO(getValues("invoice_date"), days), { shouldDirty: true });

  const onCustomer = (c) => {
    setCustomer(c);
    setValue("place_of_supply", c.state, { shouldDirty: true });
    const days = c.payment_terms_days ?? defaultDays;
    setValue("terms_option", optionForDays(days), { shouldDirty: true });
    setDueFromDays(days);
  };

  const applyProduct = (index, p) => {
    const set = (k, v) => setValue(`items.${index}.${k}`, v, { shouldDirty: true });
    set("product", p.id);
    set("description", p.name);
    set("item_code", p.item_code || "");
    set("hsn_sac", p.hsn_sac || "");
    set("unit", p.unit);
    set("unit_price", p.selling_price);
    set("gst_rate", p.gst_rate);
  };

  const addProducts = (products) => {
    const newItems = products.map((p) => ({
      ...BLANK_ITEM,
      product: p.id,
      item_code: p.item_code || "",
      hsn_sac: p.hsn_sac || "",
      description: p.name,
      unit: p.unit || "Nos",
      quantity: p.quantity,
      unit_price: p.selling_price,
      gst_rate: p.gst_rate,
    }));
    const currentItems = getValues("items") || [];
    const hasOnlyBlankRow = currentItems.length === 1
      && !currentItems[0].product && !currentItems[0].description && !currentItems[0].item_code
      && !currentItems[0].hsn_sac && !currentItems[0].unit_price && !currentItems[0].gst_rate
      && !currentItems[0].discount_type && !currentItems[0].discount_value
      && currentItems[0].unit === "Nos" && currentItems[0].quantity === "1";
    if (hasOnlyBlankRow) replace(newItems);
    else append(newItems);
    setShowBulkProductSelector(false);
  };

  const save = async (v, finalize) => {
    setError(null);
    if (!customer) { setError("Select a customer."); return; }
    const body = {
      customer: customer.id, place_of_supply: v.place_of_supply, invoice_date: v.invoice_date,
      due_date: v.due_date || undefined,
      delivery_challan_reference: v.delivery_challan_reference, notes: v.notes, terms: v.terms,
      items: v.items.map((r) => ({
        product: r.product ? Number(r.product) : null,
        item_code: r.item_code || "", hsn_sac: r.hsn_sac || "", description: r.description,
        unit: r.unit || "Nos", quantity: String(r.quantity), unit_price: String(r.unit_price),
        discount_type: r.discount_type || "", discount_value: r.discount_type ? String(r.discount_value || 0) : "0",
        gst_rate: String(r.gst_rate),
      })),
    };
    setBusy(true);
    try {
      const { data } = editing ? await api.patch(`/invoices/${id}/`, body) : await api.post("/invoices/", body);
      if (finalize) {
        try {
          await api.post(`/invoices/${data.id}/finalize/`);
          navigate(`/invoices/${data.id}`);
        } catch (err) {
          navigate(`/invoices/${data.id}`, { state: { notice: `Saved as a draft, but it could not be finalized: ${errorMessage(err)}` } });
        }
      } else {
        navigate(`/invoices/${data.id}`);
      }
    } catch (err) {
      applyFieldErrors(err, setFieldError);
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      setConfirmFinalize(false);
    }
  };

  const saveDraft = handleSubmit((v) => save(v, false));
  const saveFinalize = handleSubmit((v) => save(v, true), () => setConfirmFinalize(false));

  if (loading) return <Spinner />;

  const total = preview ? preview.grand_total : "0";

  return (
    <form onSubmit={(e) => e.preventDefault()} noValidate className="-mx-4 sm:-mx-6 -mt-4 sm:-mt-6">
      <div className="bg-white">
        <h1 className="text-xl font-semibold px-4 sm:px-6 pt-5">{editing ? "Edit Draft Invoice" : "New Invoice"}</h1>

        {error && <div className="px-4 sm:px-6 mt-3"><Alert>{error}</Alert></div>}

        {/* Customer band */}
        <div className="bg-slate-50 border-y border-slate-200 px-4 sm:px-6 py-3 mt-4">
          <FormRow label="Customer Name" required htmlFor="customer" hint={<>Not listed? <Link to="/customers/new" target="_blank" className="text-brand-600 hover:underline">Add a new customer</Link> in another tab.</>}>
            <div className="max-w-xl">
              <EntityPicker
                id="customer" endpoint="/customers/" params={{ status: "active" }} value={customer} onChange={onCustomer}
                placeholder="Select or add a customer" getLabel={(c) => c.name}
                getSub={(c) => [c.state, c.gstin].filter(Boolean).join(" · ")}
              />
            </div>
          </FormRow>
          <FormRow label="Place of Supply" htmlFor="place_of_supply" error={errors.place_of_supply}
            hint={placeOfSupply === company.state ? "Same state as your business: CGST + SGST apply." : "Different state: IGST applies."}>
            <Select id="place_of_supply" className="max-w-xs" {...register("place_of_supply")}>
              {STATES.map((s) => <option key={s}>{s}</option>)}
            </Select>
          </FormRow>
        </div>

        <div className="px-4 sm:px-6 py-3">
          <FormRow label="Invoice#" required htmlFor="invoice_number" hint="The number is assigned when you finalize, so numbers are never skipped.">
            <div className="flex items-center gap-2 max-w-xs">
              <input id="invoice_number" readOnly value={numberPreview ? `${numberPreview} (next)` : "Assigned on finalize"}
                className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-600" />
              {user.role === "admin" && (
                <Link to="/settings/company" aria-label="Invoice numbering settings" className="p-2 text-brand-600 hover:bg-slate-100 rounded-lg"><Settings size={18} /></Link>
              )}
            </div>
          </FormRow>

          <div className="flex flex-wrap items-start gap-x-8">
            <div className="w-full lg:w-auto">
              <FormRow label="Invoice Date" required htmlFor="invoice_date" error={errors.invoice_date}>
                <Input id="invoice_date" type="date" className="max-w-[12rem]" {...register("invoice_date", {
                  required: "Choose the invoice date.",
                  onChange: (e) => {
                    const opt = getValues("terms_option");
                    if (e.target.value && opt !== "custom") setDueFromDays(Number(opt));
                  },
                })} />
              </FormRow>
            </div>
            <div className="flex flex-wrap items-center gap-3 py-2">
              <label htmlFor="terms_option" className="text-sm text-slate-700">Terms</label>
              <Select id="terms_option" className="!w-40" {...register("terms_option", {
                onChange: (e) => { if (e.target.value !== "custom") setDueFromDays(Number(e.target.value)); },
              })}>
                {TERMS.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
              </Select>
              <label htmlFor="due_date" className="text-sm text-slate-700 ml-2">Due Date</label>
              <Input id="due_date" type="date" className="!w-44" aria-invalid={!!errors.due_date} {...register("due_date", {
                onChange: (e) => {
                  const days = e.target.value ? daysBetween(getValues("invoice_date"), e.target.value) : null;
                  setValue("terms_option", days == null ? "custom" : optionForDays(days), { shouldDirty: true });
                },
              })} />
              {errors.due_date && <span role="alert" className="text-xs text-red-600">{errors.due_date.message}</span>}
            </div>
          </div>

          <div className="grid gap-x-8 lg:grid-cols-2">
            <FormRow label="DC No(s)" htmlFor="delivery_challan_reference" error={errors.delivery_challan_reference}>
              <Textarea id="delivery_challan_reference" className="max-w-xs" {...register("delivery_challan_reference")} />
            </FormRow>
          </div>
        </div>

        {/* Item table */}
        <div className="px-4 sm:px-6 pb-2">
          <div className="rounded-lg border border-slate-200 bg-slate-50/60">
            <div className="px-4 py-3 font-semibold">Item Table</div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px] text-sm bg-white">
                <thead>
                  <tr className="text-xs uppercase tracking-wide text-slate-500 border-y border-slate-200 bg-slate-50">
                    <th scope="col" className="px-4 py-2 text-left font-medium">Item details</th>
                    <th scope="col" className="px-2 py-2 text-right font-medium w-28">Quantity</th>
                    <th scope="col" className="px-2 py-2 text-right font-medium w-32">Rate</th>
                    <th scope="col" className="px-2 py-2 text-right font-medium w-40">Discount</th>
                    <th scope="col" className="px-2 py-2 text-right font-medium w-28">GST %</th>
                    <th scope="col" className="px-4 py-2 text-right font-medium w-32">Amount</th>
                    <th scope="col" className="w-10"><span className="sr-only">Remove</span></th>
                  </tr>
                </thead>
                <tbody>
                  {fields.map((field, i) => {
                    const e = errors.items?.[i] || {};
                    const msg = e.description?.message || e.quantity?.message || e.unit_price?.message || e.gst_rate?.message;
                    const hasDiscount = !!items?.[i]?.discount_type;
                    const cell = "w-full rounded-md border bg-white px-2 py-1.5 text-sm text-right tabular-nums focus:outline-none focus:ring-2 focus:ring-brand-100 focus:border-brand-500 disabled:bg-slate-50 ";
                    const border = (err) => (err ? "border-red-400" : "border-transparent hover:border-slate-300");
                    return (
                      <tr key={field.id} className="border-b border-slate-100 align-top">
                        <td className="px-3 py-2">
                          <input type="hidden" {...register(`items.${i}.product`)} />
                          <input type="hidden" {...register(`items.${i}.item_code`)} />
                          <ItemInput index={i} register={register} hasError={!!e.description} onPick={(p) => applyProduct(i, p)} />
                          <div className="flex gap-2 px-2 mt-1">
                            <input aria-label={`Unit for line ${i + 1}`} placeholder="Unit" {...register(`items.${i}.unit`)}
                              className="w-16 rounded border border-slate-200 px-1.5 py-0.5 text-xs text-slate-600" />
                            <input aria-label={`HSN/SAC for line ${i + 1}`} placeholder="HSN/SAC" inputMode="numeric" maxLength={8} {...register(`items.${i}.hsn_sac`)}
                              className="w-24 rounded border border-slate-200 px-1.5 py-0.5 text-xs text-slate-600" />
                          </div>
                          {msg && <p role="alert" className="px-2 mt-1 text-xs text-red-600">Line {i + 1}: {msg}</p>}
                        </td>
                        <td className="px-2 py-2">
                          <input aria-label={`Quantity for line ${i + 1}`} type="number" min="0" step="0.001" inputMode="decimal" aria-invalid={!!e.quantity}
                            className={cell + border(e.quantity)}
                            {...register(`items.${i}.quantity`, { required: "Enter a quantity.", validate: (v) => Number(v) > 0 || "Quantity must be above 0." })} />
                        </td>
                        <td className="px-2 py-2">
                          <input aria-label={`Rate for line ${i + 1}`} type="number" min="0" step="0.01" inputMode="decimal" placeholder="0.00" aria-invalid={!!e.unit_price}
                            className={cell + border(e.unit_price)} {...register(`items.${i}.unit_price`, { required: "Enter the rate." })} />
                        </td>
                        <td className="px-2 py-2">
                          <div className="flex gap-1">
                            <input aria-label={`Discount value for line ${i + 1}`} type="number" min="0" step="0.01" inputMode="decimal" disabled={!hasDiscount}
                              className={cell + border(false)} {...register(`items.${i}.discount_value`)} />
                            <select aria-label={`Discount type for line ${i + 1}`} {...register(`items.${i}.discount_type`)}
                              className="rounded-md border border-slate-200 bg-white px-1 text-sm">
                              <option value="">—</option>
                              <option value="percent">%</option>
                              <option value="amount">₹</option>
                            </select>
                          </div>
                        </td>
                        <td className="px-2 py-2">
                          <input aria-label={`GST rate for line ${i + 1}`} type="number" min="0" max="100" step="0.01" inputMode="decimal" placeholder="0" aria-invalid={!!e.gst_rate}
                            className={cell + border(e.gst_rate)} {...register(`items.${i}.gst_rate`, { required: "Enter the GST rate (0 if none)." })} />
                        </td>
                        <td className="px-4 py-3 text-right font-medium tabular-nums">{preview?.lines?.[i] ? formatINR(preview.lines[i].taxable_amount).replace("₹", "") : "0.00"}</td>
                        <td className="pr-3 py-2 text-center">
                          {fields.length > 1 && (
                            <button type="button" aria-label={`Remove line ${i + 1}`} onClick={() => remove(i)} className="p-1 text-slate-400 hover:text-red-600"><X size={16} /></button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
          <div className="mt-3 flex gap-2">
            <Button type="button" variant="secondary" className="!bg-brand-50 !text-brand-700 !border-brand-100" onClick={() => append({ ...BLANK_ITEM })}>
              <Plus size={16} /> Add New Row
            </Button>
            <Button type="button" variant="secondary" onClick={() => setShowBulkProductSelector((show) => !show)}>
              <Plus size={16} /> {showBulkProductSelector ? "Close bulk add" : "Add products in bulk"}
            </Button>
          </div>
          {showBulkProductSelector && (
            <BulkProductSelector onAdd={addProducts} onCancel={() => setShowBulkProductSelector(false)} />
          )}
        </div>

        {/* Notes + totals */}
        <div className="px-4 sm:px-6 py-4 grid gap-8 lg:grid-cols-2">
          <div className="space-y-4">
            <div>
              <label htmlFor="notes" className="block text-sm font-medium mb-1">Customer Notes</label>
              <Textarea id="notes" {...register("notes")} />
              <p className="text-xs text-slate-500 mt-1">Will be displayed on the invoice</p>
            </div>
            <div>
              <label htmlFor="terms" className="block text-sm font-medium mb-1">Terms &amp; Conditions</label>
              <Textarea id="terms" rows={4} {...register("terms")} />
            </div>
          </div>
          <div>
            <div className="flex items-baseline justify-between border-b border-slate-200 pb-3">
              <span className="text-lg font-semibold text-slate-600">Total ( ₹ )</span>
              <span className="text-xl font-semibold tabular-nums">{formatINR(total).replace("₹", "")}</span>
            </div>
            {previewError && <div className="mt-3"><Alert>{previewError}</Alert></div>}
            {!previewError && !preview && <p className="mt-3 text-xs text-slate-500">Totals update once every line has a quantity, rate and GST rate.</p>}
            {preview && showSummary && <SummaryRows preview={preview} />}
            <button type="button" onClick={() => setShowSummary((s) => !s)} disabled={!preview}
              className="mt-2 ml-auto flex items-center gap-1 text-sm font-medium text-brand-600 hover:underline disabled:text-slate-400 disabled:no-underline">
              {showSummary ? "Hide" : "Show"} Total Summary {showSummary ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>
          </div>
        </div>
      </div>

      {/* Sticky action bar */}
      <div className="sticky bottom-0 z-10 flex flex-wrap gap-2 border-t border-slate-200 bg-white px-4 sm:px-6 py-3">
        <Button type="button" variant="secondary" onClick={saveDraft} loading={busy && !confirmFinalize}>Save as Draft</Button>
        <Button type="button" onClick={() => setConfirmFinalize(true)} disabled={busy}>Save and Finalize</Button>
        <Button type="button" variant="secondary" onClick={() => navigate(editing ? `/invoices/${id}` : "/invoices")}>Cancel</Button>
      </div>

      <ConfirmDialog
        open={confirmFinalize} title="Save and finalize?" confirmLabel="Finalize" loading={busy}
        message="The invoice is saved, given its number, and locked. To change it afterwards you would have to cancel it or issue a credit note."
        onConfirm={saveFinalize} onCancel={() => setConfirmFinalize(false)}
      />
    </form>
  );
}

export default function InvoiceFormPage() {
  const { company } = useCompany();
  if (!company) return <Spinner />;
  return <InvoiceForm company={company} />;
}
