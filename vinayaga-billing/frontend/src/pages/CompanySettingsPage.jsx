import { useRef, useState, useEffect } from "react";
import { useForm } from "react-hook-form";
import { ImagePlus, Trash2 } from "lucide-react";
import api from "../api";
import { useCompany } from "../auth/CompanyContext";
import { Alert, Button, Card, Field, Input, PageHeader, Select, Spinner, Textarea } from "../components/ui";
import { MONTHS, STATES } from "../utils/constants";
import { applyFieldErrors, errorMessage } from "../utils/errors";

const TEMPLATE_PRESETS = [
  { value: "{PREFIX}/{FY}/{NUM}", label: "Slash with FY — {PREFIX}/{FY}/{NUM}" },
  { value: "{PREFIX}-{FY}-{NUM}", label: "Hyphen with FY — {PREFIX}-{FY}-{NUM}" },
  { value: "{PREFIX}/{NUM}", label: "Prefix & Number — {PREFIX}/{NUM}" },
  { value: "{PREFIX}-{NUM}", label: "Hyphen Prefix & Number — {PREFIX}-{NUM}" },
  { value: "{FY}/{PREFIX}/{NUM}", label: "FY First — {FY}/{PREFIX}/{NUM}" },
  { value: "custom", label: "Custom template…" },
];

function formatNumberPreview({ prefix, fy_label, number_template, next_number, padding }) {
  const p = String(prefix || "").trim();
  const fy = String(fy_label || "").trim();
  const pad = Math.min(10, Math.max(1, Number(padding) || 1));
  const rawNum = String(next_number ?? "").trim();
  const num = rawNum ? rawNum.padStart(pad, "0") : "".padStart(pad, "0");
  const tpl = String(number_template || "{PREFIX}/{FY}/{NUM}").trim().toUpperCase() || "{PREFIX}/{FY}/{NUM}";

  const replaced = tpl
    .replaceAll("{PREFIX}", p)
    .replaceAll("{FY}", fy)
    .replaceAll("{NUM}", num);

  return replaced
    .split("/")
    .map((seg) =>
      seg
        .split("-")
        .filter((part) => part.trim().length > 0)
        .join("-")
    )
    .filter((seg) => seg.trim().length > 0)
    .join("/");
}

const toForm = (c) => ({
  name: c.name || "", address: c.address || "", state: c.state || "Tamil Nadu", country: c.country || "India",
  pin_code: c.pin_code || "", phone: c.phone || "", email: c.email || "", website: c.website || "",
  gstin: c.gstin || "", gstin_verified: !!c.gstin_verified, authorized_signatory: c.authorized_signatory || "",
  bank_details: c.bank_details || "", currency: c.currency || "INR",
  financial_year_start_month: c.financial_year_start_month ?? 4,
  default_payment_terms_days: c.default_payment_terms_days ?? 30,
  invoice_footer: c.invoice_footer || "", terms_and_conditions: c.terms_and_conditions || "",
});

function useSaveMessage() {
  const [msg, setMsg] = useState(null);
  return [msg, setMsg];
}

function DetailsForm({ company, onSaved }) {
  const [msg, setMsg] = useSaveMessage();
  const { register, handleSubmit, setError, setValue, reset, formState: { errors, isSubmitting } } =
    useForm({ defaultValues: toForm(company) });

  const onSubmit = async (v) => {
    setMsg(null);
    try {
      const { data } = await api.patch("/company/profile/", {
        ...v,
        financial_year_start_month: Number(v.financial_year_start_month),
        default_payment_terms_days: Number(v.default_payment_terms_days),
      });
      onSaved(data);
      reset(toForm(data));
      setMsg({ type: "success", text: "Company details saved." });
    } catch (err) {
      if (applyFieldErrors(err, setError)) setMsg({ type: "error", text: "Please correct the highlighted fields." });
      else setMsg({ type: "error", text: errorMessage(err) });
    }
  };

  return (
    <Card title="Company details" description="These appear on invoices, estimates and PDFs.">
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="grid gap-4 sm:grid-cols-2">
        {msg && <div className="sm:col-span-2"><Alert type={msg.type}>{msg.text}</Alert></div>}
        <div className="sm:col-span-2">
          <Field label="Company name" htmlFor="name" error={errors.name} required>
            <Input id="name" {...register("name", { required: "Company name is required." })} />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Registered address" htmlFor="address" error={errors.address}>
            <Textarea id="address" {...register("address")} />
          </Field>
        </div>
        <Field label="State" htmlFor="state" error={errors.state} hint="Used to decide CGST/SGST vs IGST.">
          <Select id="state" {...register("state")}>{STATES.map((s) => <option key={s}>{s}</option>)}</Select>
        </Field>
        <Field label="Country" htmlFor="country" error={errors.country}>
          <Input id="country" {...register("country")} />
        </Field>
        <Field label="PIN code" htmlFor="pin_code" error={errors.pin_code}>
          <Input id="pin_code" inputMode="numeric" maxLength={6} {...register("pin_code")} />
        </Field>
        <Field label="Phone" htmlFor="phone" error={errors.phone}>
          <Input id="phone" type="tel" {...register("phone")} />
        </Field>
        <Field label="Email" htmlFor="email" error={errors.email}>
          <Input id="email" type="email" {...register("email")} />
        </Field>
        <Field label="Website" htmlFor="website" error={errors.website}>
          <Input id="website" type="url" placeholder="https://" {...register("website")} />
        </Field>
        <Field label="GSTIN" htmlFor="gstin" error={errors.gstin} hint="15 characters. Checked for format and checksum.">
          <Input id="gstin" maxLength={15} className="uppercase"
            {...register("gstin", { onChange: () => setValue("gstin_verified", false, { shouldDirty: true }) })} />
        </Field>
        <div className="flex items-end pb-2">
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" {...register("gstin_verified")} />
            <span>I have verified this GSTIN against our GST registration certificate.</span>
          </label>
        </div>
        <Field label="Authorized signatory" htmlFor="authorized_signatory" error={errors.authorized_signatory}>
          <Input id="authorized_signatory" {...register("authorized_signatory")} />
        </Field>
        <Field label="Currency" htmlFor="currency" error={errors.currency}>
          <Input id="currency" maxLength={3} className="uppercase" {...register("currency")} />
        </Field>
        <Field label="Financial year starts in" htmlFor="fy" error={errors.financial_year_start_month}>
          <Select id="fy" {...register("financial_year_start_month")}>
            {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
          </Select>
        </Field>
        <Field label="Default payment terms (days)" htmlFor="terms_days" error={errors.default_payment_terms_days}>
          <Input id="terms_days" type="number" min={0} max={365} {...register("default_payment_terms_days")} />
        </Field>
        <div className="sm:col-span-2">
          <Field label="Bank account details" htmlFor="bank_details" error={errors.bank_details} hint="Shown on invoices as payment instructions. Leave blank to omit.">
            <Textarea id="bank_details" {...register("bank_details")} />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Invoice footer" htmlFor="invoice_footer" error={errors.invoice_footer}>
            <Textarea id="invoice_footer" {...register("invoice_footer")} />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Terms and conditions" htmlFor="terms" error={errors.terms_and_conditions}>
            <Textarea id="terms" rows={4} {...register("terms_and_conditions")} />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Button type="submit" loading={isSubmitting}>Save company details</Button>
        </div>
      </form>
    </Card>
  );
}

function NumberingForm() {
  const [seq, setSeq] = useState(null);
  const [preset, setPreset] = useState("{PREFIX}/{FY}/{NUM}");
  const [msg, setMsg] = useSaveMessage();
  const { register, handleSubmit, setError, reset, setValue, watch, formState: { errors, isSubmitting } } = useForm();

  useEffect(() => {
    api.get("/company/settings/").then(({ data }) => {
      const tpl = (data.number_template || "{PREFIX}/{FY}/{NUM}").toUpperCase();
      const hydrated = { ...data, number_template: tpl };
      setSeq(hydrated);
      reset(hydrated);
      const matched = TEMPLATE_PRESETS.some((item) => item.value === tpl);
      setPreset(matched ? tpl : "custom");
    }).catch((err) => setMsg({ type: "error", text: errorMessage(err) }));
  }, [reset, setMsg]);

  const onSubmit = async (v) => {
    setMsg(null);
    try {
      const { data } = await api.patch("/company/settings/", {
        prefix: v.prefix,
        fy_label: v.fy_label,
        number_template: v.number_template,
        next_number: Number(v.next_number),
        padding: Number(v.padding),
      });
      const tpl = (data.number_template || "{PREFIX}/{FY}/{NUM}").toUpperCase();
      const hydrated = { ...data, number_template: tpl };
      setSeq(hydrated);
      reset(hydrated);
      setPreset(TEMPLATE_PRESETS.some((item) => item.value === tpl) ? tpl : "custom");
      setMsg({ type: "success", text: "Invoice numbering saved." });
    } catch (err) {
      if (applyFieldErrors(err, setError)) setMsg({ type: "error", text: "Please correct the highlighted fields." });
      else setMsg({ type: "error", text: errorMessage(err) });
    }
  };

  const [p, fy, tpl, n, pad] = watch(["prefix", "fy_label", "number_template", "next_number", "padding"]);
  const preview = formatNumberPreview({
    prefix: p,
    fy_label: fy,
    number_template: tpl,
    next_number: n,
    padding: pad,
  });

  return (
    <Card title="Invoice numbering" description="Choose the format template and next number. Numbers are never reused.">
      {!seq && !msg ? <Spinner /> : (
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="grid gap-4 sm:grid-cols-2">
          {msg && <div className="sm:col-span-2"><Alert type={msg.type}>{msg.text}</Alert></div>}
          <Field label="Template preset" htmlFor="template_preset" hint="Pick a standard format or choose Custom template.">
            <Select
              id="template_preset"
              value={preset}
              onChange={(e) => {
                const chosen = e.target.value;
                setPreset(chosen);
                if (chosen !== "custom") {
                  setValue("number_template", chosen, { shouldDirty: true });
                }
              }}
            >
              {TEMPLATE_PRESETS.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </Select>
          </Field>
          <Field
            label="Number template"
            htmlFor="number_template"
            error={errors.number_template}
            hint="Use {PREFIX}, {FY}, and {NUM} (must include {NUM})."
          >
            <Input
              id="number_template"
              maxLength={80}
              className="uppercase font-mono"
              {...register("number_template", {
                onChange: (e) => {
                  const val = e.target.value.toUpperCase();
                  setPreset(TEMPLATE_PRESETS.some((item) => item.value === val) ? val : "custom");
                },
              })}
            />
          </Field>
          <Field label="Prefix" htmlFor="prefix" error={errors.prefix}>
            <Input id="prefix" maxLength={20} {...register("prefix")} />
          </Field>
          <Field label="Financial year label" htmlFor="fy_label" error={errors.fy_label} hint="Optional, like 2026-27.">
            <Input id="fy_label" placeholder="2026-27" {...register("fy_label")} />
          </Field>
          <Field label="Next number" htmlFor="next_number" error={errors.next_number}>
            <Input id="next_number" type="number" min={1} {...register("next_number")} />
          </Field>
          <Field label="Number of digits" htmlFor="padding" error={errors.padding}>
            <Input id="padding" type="number" min={1} max={10} {...register("padding")} />
          </Field>
          <p className="sm:col-span-2 text-sm text-slate-600">Next invoice number: <strong>{preview || "—"}</strong></p>
          <div className="sm:col-span-2"><Button type="submit" loading={isSubmitting}>Save numbering</Button></div>
        </form>
      )}
    </Card>
  );
}

function LogoCard({ company, onSaved }) {
  const input = useRef(null);
  const [msg, setMsg] = useSaveMessage();
  const [busy, setBusy] = useState(false);

  const upload = async (file) => {
    if (!file) return;
    setMsg(null); setBusy(true);
    try {
      const body = new FormData();
      body.append("logo", file);
      const { data } = await api.patch("/company/profile/", body);
      onSaved(data);
      setMsg({ type: "success", text: "Logo updated." });
    } catch (err) {
      setMsg({ type: "error", text: errorMessage(err, "Could not upload the logo.") });
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };

  const remove = async () => {
    setMsg(null); setBusy(true);
    try {
      const { data } = await api.patch("/company/profile/", { logo: null });
      onSaved(data);
      setMsg({ type: "success", text: "Logo removed." });
    } catch (err) {
      setMsg({ type: "error", text: errorMessage(err) });
    } finally { setBusy(false); }
  };

  return (
    <Card title="Company logo" description="PNG, JPEG or WebP, up to 2 MB. Shown on invoices and PDFs.">
      <div className="flex flex-wrap items-center gap-4">
        <div className="h-20 w-20 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-center overflow-hidden">
          {company.logo ? <img src={company.logo} alt="Company logo" className="max-h-full max-w-full object-contain" /> : <ImagePlus className="text-slate-300" />}
        </div>
        <div className="space-y-2">
          <input ref={input} id="logo" type="file" accept="image/png,image/jpeg,image/webp" className="sr-only"
            onChange={(e) => upload(e.target.files?.[0])} />
          <div className="flex gap-2">
            <Button type="button" variant="secondary" loading={busy} onClick={() => input.current?.click()}>
              {company.logo ? "Replace logo" : "Upload logo"}
            </Button>
            {company.logo && <Button type="button" variant="secondary" onClick={remove} disabled={busy}><Trash2 size={16} /> Remove</Button>}
          </div>
        </div>
      </div>
      {msg && <div className="mt-4"><Alert type={msg.type}>{msg.text}</Alert></div>}
    </Card>
  );
}

export default function CompanySettingsPage() {
  const { company, setCompany } = useCompany();
  if (!company) return <Spinner />;
  return (
    <>
      <PageHeader title="Company settings" subtitle="Details used on every invoice, estimate and PDF." />
      <div className="space-y-6">
        <LogoCard company={company} onSaved={setCompany} />
        <DetailsForm company={company} onSaved={setCompany} />
        <NumberingForm />
      </div>
    </>
  );
}