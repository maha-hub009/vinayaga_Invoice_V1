import { useEffect, useState } from "react";
import { MessageCircle } from "lucide-react";
import api from "../api";
import { Alert, Button, Field, Input, Textarea } from "./ui";
import { downloadBlob, formatDate, formatINR } from "../utils/format";
import { applyFieldErrors, errorMessage } from "../utils/errors";

export default function SendWhatsAppModal({ open, invoice, companyName, onClose, onSent }) {
  const [phone, setPhone] = useState("");
  const [message, setMessage] = useState("");
  const [downloadPdfToo, setDownloadPdfToo] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});

  useEffect(() => {
    if (!open || !invoice) return;
    setError(null);
    setFieldErrors({});
    const seller = invoice.company_snapshot?.name || companyName || "Vinayaga Engineering Works";
    setPhone("");
    setMessage(
      `Hello ${invoice.bill_to_name},\n` +
      `Invoice *${invoice.number}* from *${seller}*:\n` +
      `- Date: ${formatDate(invoice.invoice_date)}\n` +
      `- Due Date: ${formatDate(invoice.due_date)}\n` +
      `- Grand Total: ${formatINR(invoice.grand_total)}\n` +
      `- Balance Due: ${formatINR(invoice.balance_due)}\n` +
      `Thank you for your business.`
    );

    if (invoice.customer) {
      api
        .get(`/customers/${invoice.customer}/`)
        .then(({ data }) => {
          const custPhone = data?.phone || data?.whatsapp_number || "";
          if (custPhone) setPhone(custPhone);
        })
        .catch(() => {});
    }
  }, [open, invoice, companyName]);

  if (!open || !invoice) return null;

  const handleSend = async (e) => {
    e.preventDefault();
    setError(null);
    setFieldErrors({});
    if (!phone.trim()) {
      setFieldErrors({ phone: "Enter the customer's WhatsApp / phone number." });
      return;
    }

    setBusy(true);
    try {
      const { data } = await api.post(`/invoices/${invoice.id}/send-whatsapp/`, {
        phone: phone.trim(),
        message,
      });

      if (downloadPdfToo) {
        const pdfRes = await api.get(`/invoices/${invoice.id}/pdf/`, { responseType: "blob" });
        const safeNum = (invoice.number || `Draft-${invoice.id}`).replace(/\//g, "-");
        downloadBlob(pdfRes.data, `Invoice-${safeNum}.pdf`);
      }

      window.open(data.whatsapp_url, "_blank", "noopener,noreferrer");
      onSent?.(data.invoice, data.phone);
      onClose();
    } catch (err) {
      const mapped = {};
      if (applyFieldErrors(err, (field, obj) => { mapped[field] = obj.message; })) {
        setFieldErrors(mapped);
      } else {
        setError(errorMessage(err, "Could not prepare WhatsApp message."));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="send-whatsapp-title"
        className="w-full max-w-lg rounded-xl bg-white p-5 shadow-xl"
      >
        <div className="flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
            <MessageCircle size={18} />
          </div>
          <div>
            <h2 id="send-whatsapp-title" className="text-lg font-semibold">
              Send Invoice via WhatsApp
            </h2>
            <p className="text-xs text-slate-500">
              {invoice.number} · {invoice.bill_to_name} ({formatINR(invoice.grand_total)})
            </p>
          </div>
        </div>

        <form onSubmit={handleSend} noValidate className="mt-4 space-y-3">
          {error && <Alert>{error}</Alert>}

          <Field
            label="WhatsApp / Mobile Number"
            htmlFor="wa_phone"
            error={fieldErrors.phone}
            required
            hint="Include country code or enter a 10-digit Indian mobile number (91 added automatically)."
          >
            <Input
              id="wa_phone"
              type="tel"
              placeholder="9876543210 or 919876543210"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </Field>

          <Field label="WhatsApp Message" htmlFor="wa_message" error={fieldErrors.message} required>
            <Textarea
              id="wa_message"
              rows={6}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
          </Field>

          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={downloadPdfToo}
              onChange={(e) => setDownloadPdfToo(e.target.checked)}
            />
            Download Invoice PDF automatically so you can attach it in WhatsApp
          </label>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={onClose} disabled={busy}>
              Cancel
            </Button>
            <Button type="submit" loading={busy}>
              <MessageCircle size={16} /> Send via WhatsApp
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}