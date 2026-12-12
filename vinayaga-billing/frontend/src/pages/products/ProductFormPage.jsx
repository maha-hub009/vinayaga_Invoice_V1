import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import api from "../../api";
import { Alert, Button, Card, Field, Input, PageHeader, Spinner, Textarea } from "../../components/ui";
import { UNIT_SUGGESTIONS } from "../../utils/constants";
import { applyFieldErrors, errorMessage } from "../../utils/errors";

const EMPTY = { name: "", item_code: "", description: "", unit: "Nos", selling_price: "", gst_rate: "", hsn_sac: "", is_active: true };

export default function ProductFormPage() {
  const { id } = useParams();
  const editing = !!id;
  const navigate = useNavigate();
  const [loading, setLoading] = useState(editing);
  const [error, setError] = useState(null);
  const { register, handleSubmit, reset, setError: setFieldError, formState: { errors, isSubmitting } } =
    useForm({ defaultValues: EMPTY });

  useEffect(() => {
    if (!editing) return;
    api.get(`/products/${id}/`)
      .then(({ data }) => reset({ ...EMPTY, ...Object.fromEntries(Object.entries(data).map(([k, v]) => [k, v ?? ""])) }))
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [editing, id, reset]);

  const onSubmit = async (v) => {
    setError(null);
    try {
      const body = { ...v, selling_price: String(v.selling_price), gst_rate: String(v.gst_rate) };
      if (editing) await api.patch(`/products/${id}/`, body);
      else await api.post("/products/", body);
      navigate("/products");
    } catch (err) {
      if (applyFieldErrors(err, setFieldError)) setError("Please correct the highlighted fields.");
      else setError(errorMessage(err));
    }
  };

  if (loading) return <Spinner />;

  return (
    <>
      <PageHeader title={editing ? "Edit product" : "Add product"} />
      <Card>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="grid gap-4 sm:grid-cols-2">
          {error && <div className="sm:col-span-2"><Alert>{error}</Alert></div>}
          <div className="sm:col-span-2">
            <Field label="Product or service name" htmlFor="name" error={errors.name} required>
              <Input id="name" {...register("name", { required: "Enter the product name." })} />
            </Field>
          </div>
          <Field label="Item code" htmlFor="item_code" error={errors.item_code} hint="Optional. Must be unique.">
            <Input id="item_code" {...register("item_code")} />
          </Field>
          <Field label="HSN/SAC code" htmlFor="hsn_sac" error={errors.hsn_sac} hint="4 to 8 digits, where applicable.">
            <Input id="hsn_sac" inputMode="numeric" maxLength={8} {...register("hsn_sac")} />
          </Field>
          <Field label="Unit" htmlFor="unit" error={errors.unit} required>
            <Input id="unit" list="unit-list" {...register("unit", { required: "Enter a unit." })} />
            <datalist id="unit-list">{UNIT_SUGGESTIONS.map((u) => <option key={u} value={u} />)}</datalist>
          </Field>
          <Field label="Selling price (₹)" htmlFor="selling_price" error={errors.selling_price} required>
            <Input id="selling_price" type="number" min={0} step="0.01" inputMode="decimal"
              {...register("selling_price", { required: "Enter the selling price." })} />
          </Field>
          <Field label="GST rate (%)" htmlFor="gst_rate" error={errors.gst_rate} required
            hint="Enter the rate that applies to this item (0 for exempt or nil-rated). Check it against the current GST rate for its HSN/SAC.">
            <Input id="gst_rate" type="number" min={0} max={100} step="0.01" inputMode="decimal"
              {...register("gst_rate", { required: "Enter the GST rate (0 if none)." })} />
          </Field>
          <div className="flex items-end pb-2">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" {...register("is_active")} /> Active (available on new invoices)
            </label>
          </div>
          <div className="sm:col-span-2">
            <Field label="Description" htmlFor="description" error={errors.description}>
              <Textarea id="description" {...register("description")} />
            </Field>
          </div>
          <div className="sm:col-span-2 flex gap-2">
            <Button type="submit" loading={isSubmitting}>{editing ? "Save changes" : "Create product"}</Button>
            <Button type="button" variant="secondary" onClick={() => navigate("/products")}>Cancel</Button>
          </div>
        </form>
      </Card>
    </>
  );
}
