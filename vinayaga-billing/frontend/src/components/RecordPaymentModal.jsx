import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import api from "../api";
import { Alert, Button, Field, Input, Select, Textarea } from "./ui";
import { formatINR, todayISO } from "../utils/format";
import { applyFieldErrors, errorMessage } from "../utils/errors";

const METHODS = [
  { value: "bank_transfer", label: "Bank Transfer" },
  { value: "upi", label: "UPI" },
  { value: "cash", label: "Cash" },
  { value: "cheque", label: "Cheque" },
  { value: "other", label: "Other" },
];

export default function RecordPaymentModal({ open, invoice, onClose, onSaved }) {
  const [error, setError] = useState(null);
  const balanceDue = Number(invoice?.balance_due ?? 0);

  const {
    register,
    handleSubmit,
    reset,
    setValue,
    setError: setFieldError,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: {
      payment_date: todayISO(),
      amount: balanceDue > 0 ? balanceDue.toFixed(2) : "",
      method: "bank_transfer",
      reference_number: "",
      notes: "",
    },
  });

  useEffect(() => {
    if (!open || !invoice) return;
    setError(null);
    const bal = Number(invoice.balance_due ?? 0);
    reset({
      payment_date: todayISO(),
      amount: bal > 0 ? bal.toFixed(2) : "",
      method: "bank_transfer",
      reference_number: "",
      notes: "",
    });
  }, [open, invoice, reset]);

  if (!open || !invoice) return null;

  const onSubmit = async (values) => {
    setError(null);
    const numAmt = Number(values.amount);
    if (!Number.isFinite(numAmt) || numAmt <= 0) {
      setFieldError("amount", { type: "manual", message: "Enter an amount greater than zero." });
      return;
    }
    if (numAmt > balanceDue + 0.0001) {
      setFieldError("amount", {
        type: "manual",
        message: `Cannot exceed remaining balance due (${formatINR(balanceDue)}).`,
      });
      return;
    }

    try {
      const { data } = await api.post("/payments/", {
        invoice: invoice.id,
        payment_date: values.payment_date,
        amount: String(values.amount),
        method: values.method,
        reference_number: values.reference_number.trim(),
        notes: values.notes.trim(),
      });
      onSaved?.(data);
      onClose();
    } catch (err) {
      if (!applyFieldErrors(err, setFieldError)) setError(errorMessage(err));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="record-payment-title"
        className="w-full max-w-md rounded-xl bg-white p-5 shadow-xl"
      >
        <h2 id="record-payment-title" className="text-lg font-semibold">
          Record payment
        </h2>
        <div className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm space-y-1">
          <div className="flex justify-between">
            <span className="text-slate-500">Invoice</span>
            <span className="font-medium">{invoice.number || `Draft #${invoice.id}`}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Customer</span>
            <span>{invoice.bill_to_name}</span>
          </div>
          <div className="flex justify-between pt-1 border-t border-slate-200 font-semibold">
            <span>Balance due</span>
            <span className="tabular-nums text-amber-700">{formatINR(balanceDue)}</span>
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-4 space-y-3">
          {error && <Alert>{error}</Alert>}

          <Field label="Payment date" htmlFor="pay_date" error={errors.payment_date} required>
            <Input
              id="pay_date"
              type="date"
              {...register("payment_date", { required: "Choose a payment date." })}
            />
          </Field>

          <Field label="Amount received (₹)" htmlFor="pay_amount" error={errors.amount} required>
            <div className="space-y-1.5">
              <Input
                id="pay_amount"
                type="number"
                step="0.01"
                min="0.01"
                inputMode="decimal"
                {...register("amount", { required: "Enter the amount received." })}
              />
              {balanceDue > 0 && (
                <button
                  type="button"
                  onClick={() => setValue("amount", balanceDue.toFixed(2), { shouldValidate: true })}
                  className="text-xs font-medium text-brand-600 hover:underline"
                >
                  Fill full balance ({formatINR(balanceDue)})
                </button>
              )}
            </div>
          </Field>

          <Field label="Payment method" htmlFor="pay_method" error={errors.method} required>
            <Select id="pay_method" {...register("method", { required: "Choose a payment method." })}>
              {METHODS.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </Select>
          </Field>

          <Field label="Transaction reference" htmlFor="pay_ref" error={errors.reference_number} hint="UPI ref, UTR, cheque no., etc.">
            <Input id="pay_ref" {...register("reference_number")} />
          </Field>

          <Field label="Notes" htmlFor="pay_notes" error={errors.notes}>
            <Textarea id="pay_notes" rows={2} {...register("notes")} />
          </Field>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={onClose} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button type="submit" loading={isSubmitting}>
              Save payment
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}