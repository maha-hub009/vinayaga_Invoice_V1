import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import api from "../../api";
import { Alert, Button, Card, Field, Input, PageHeader, Select, Spinner, Textarea } from "../../components/ui";
import { STATES, STATE_BY_GST_CODE } from "../../utils/constants";
import { applyFieldErrors, errorMessage } from "../../utils/errors";

const EMPTY = {
  name: "", contact_person: "", billing_address: "", shipping_address: "", phone: "", email: "",
  gstin: "", state: "Tamil Nadu", country: "India", payment_terms_days: "", notes: "",
};

const toForm = (c) => ({ ...EMPTY, ...Object.fromEntries(Object.entries(c).map(([k, v]) => [k, v ?? ""])) });

export default function CustomerFormPage() {
  const { id } = useParams();
  const editing = !!id;
  const navigate = useNavigate();
  const [loading, setLoading] = useState(editing);
  const [error, setError] = useState(null);
  const { register, handleSubmit, reset, setValue, setError: setFieldError, formState: { errors, isSubmitting } } =
    useForm({ defaultValues: EMPTY });

  useEffect(() => {
    if (!editing) return;
    api.get(`/customers/${id}/`)
      .then(({ data }) => reset(toForm(data)))
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [editing, id, reset]);

  const onSubmit = async (v) => {
    setError(null);
    const body = {
      ...v,
      gstin: v.gstin.trim().toUpperCase(),
      payment_terms_days: v.payment_terms_days === "" ? null : Number(v.payment_terms_days),
    };
    try {
      const { data } = editing ? await api.patch(`/customers/${id}/`, body) : await api.post("/customers/", body);
      navigate(`/customers/${data.id}`);
    } catch (err) {
      if (applyFieldErrors(err, setFieldError)) setError("Please correct the highlighted fields.");
      else setError(errorMessage(err));
    }
  };

  const onGstinChange = (e) => {
    const value = e.target.value.trim().toUpperCase();
    const state = value.length >= 2 ? STATE_BY_GST_CODE[value.slice(0, 2)] : null;
    if (value.length === 15 && state) setValue("state", state, { shouldDirty: true });
  };

  if (loading) return <Spinner />;

  return (
    <>
      <PageHeader title={editing ? "Edit customer" : "Add customer"} />
      <Card>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="grid gap-4 sm:grid-cols-2">
          {error && <div className="sm:col-span-2"><Alert>{error}</Alert></div>}
          <div className="sm:col-span-2">
            <Field label="Customer or business name" htmlFor="name" error={errors.name} required>
              <Input id="name" {...register("name", { required: "Enter the customer name." })} />
            </Field>
          </div>
          <Field label="Contact person" htmlFor="contact_person" error={errors.contact_person}>
            <Input id="contact_person" {...register("contact_person")} />
          </Field>
          <Field label="Phone" htmlFor="phone" error={errors.phone}>
            <Input id="phone" type="tel" {...register("phone")} />
          </Field>
          <Field label="Email" htmlFor="email" error={errors.email}>
            <Input id="email" type="email" {...register("email")} />
          </Field>
          <Field label="GSTIN" htmlFor="gstin" error={errors.gstin} hint="Leave blank for unregistered customers.">
            <Input id="gstin" maxLength={15} className="uppercase" {...register("gstin", { onChange: onGstinChange })} />
          </Field>
          <Field label="State" htmlFor="state" error={errors.state} required hint="Decides CGST/SGST or IGST on invoices.">
            <Select id="state" {...register("state", { required: "Select a state." })}>
              {STATES.map((s) => <option key={s}>{s}</option>)}
            </Select>
          </Field>
          <Field label="Country" htmlFor="country" error={errors.country}>
            <Input id="country" {...register("country")} />
          </Field>
          <div className="sm:col-span-2">
            <Field label="Billing address" htmlFor="billing_address" error={errors.billing_address}>
              <Textarea id="billing_address" {...register("billing_address")} />
            </Field>
          </div>
          <div className="sm:col-span-2">
            <Field label="Shipping address" htmlFor="shipping_address" error={errors.shipping_address} hint="Leave blank if same as billing.">
              <Textarea id="shipping_address" {...register("shipping_address")} />
            </Field>
          </div>
          <Field label="Payment terms (days)" htmlFor="payment_terms_days" error={errors.payment_terms_days} hint="Blank uses the company default.">
            <Input id="payment_terms_days" type="number" min={0} max={365} {...register("payment_terms_days")} />
          </Field>
          <div className="sm:col-span-2">
            <Field label="Notes" htmlFor="notes" error={errors.notes}>
              <Textarea id="notes" {...register("notes")} />
            </Field>
          </div>
          <div className="sm:col-span-2 flex gap-2">
            <Button type="submit" loading={isSubmitting}>{editing ? "Save changes" : "Create customer"}</Button>
            <Button type="button" variant="secondary" onClick={() => navigate(editing ? `/customers/${id}` : "/customers")}>Cancel</Button>
          </div>
        </form>
      </Card>
    </>
  );
}
