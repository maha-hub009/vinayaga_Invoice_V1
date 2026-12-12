import { useEffect, useState } from "react";
import { Mail } from "lucide-react";
import api from "../api";
import { Alert, Button, Field, Input, Textarea } from "./ui";
import { downloadBlob, formatDate, formatINR } from "../utils/format";
import { applyFieldErrors, errorMessage } from "../utils/errors";

export default function SendGmailModal({ open, invoice, companyName, onClose, onSent }) {
  const [toEmail, setToEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [downloadPdfToo, setDownloadPdfToo] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});

  useEffect(() => {
    if (!open || !invoice) return;
    setError(null);
    setFieldErrors({});
    const seller = invoice.company_snapshot?.name || companyName || "Vinayaga Engineering Works";
    setToEmail("");
    setSubject(`Invoice ${invoice.number} from ${seller}`);
    setBody(
      `Dear ${invoice.bill_to_name},\n\n` +
      `Please find attached Invoice ${invoice.number} dated ${formatDate(invoice.invoice_date)}.\n` +
      `Grand Total: ${formatINR(invoice.grand_total)}\n` +
      `Balance Due: ${formatINR(invoice.balance_due)}\n` +
      `Due Date: ${formatDate(invoice.due_date)}\n\n` +
      `Thank you for your business.\n${seller}`
    );

    if (invoice.customer) {
      api
        .get(`/customers/${invoice.customer}/`)
        .then(({ data }) => {
          if (data?.email) setToEmail(data.email);
        })
        .catch(() => {});
    }
  }, [open, invoice, companyName]);

  if (!open || !invoice) return null;

  const handleSend = async (e) => {
    e.preventDefault();
    setError(null);
    setFieldErrors({});
    if (!toEmail.trim()) {
      setFieldErrors({ to_email: "Enter the customer's Gmail / email address." });
      return;
    }

    setBusy(true);
    try {
      const { data } = await api.post(`/invoices/${invoice.id}/send-gmail/`, {
        to_email: toEmail.trim(),
        subject: subject.trim(),
        body,
      });

      if (data.delivery_mode === "gmail_web") {
        if (downloadPdfToo) {
          const pdfRes = await api.get(`/invoices/${invoice.id}/pdf/`, { responseType: "blob" });
          const safeNum = (invoice.number || `Draft-${invoice.id}`).replace(/\//g, "-");
          downloadBlob(pdfRes.data, `Invoice-${safeNum}.pdf`);
        }
        window.open(data.gmail_compose_url, "_blank", "noopener,noreferrer");
      }

      onSent?.(data.invoice, data.delivery_mode);
      onClose();
    } catch (err) {
      const mapped = {};
      if (applyFieldErrors(err, (field, obj) => { mapped[field] = obj.message; })) {
        setFieldErrors(mapped);
      } else {
        setError(errorMessage(err, "Could not send invoice via Gmail."));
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
        aria-labelledby="send-gmail-title"
        className="w-full max-w-lg rounded-xl bg-white p-5 shadow-xl"
      >
        <div className="flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-red-50 text-red-600">
            <Mail size={18} />
          </div>
          <div>
            <h2 id="send-gmail-title" className="text-lg font-semibold">
              Send Invoice via Gmail
            </h2>
            <p className="text-xs text-slate-500">
              {invoice.number} · {invoice.bill_to_name} ({formatINR(invoice.grand_total)})
            </p>
          </div>
        </div>

        <form onSubmit={handleSend} noValidate className="mt-4 space-y-3">
          {error && <Alert>{error}</Alert>}

          <Field
            label="Recipient Gmail / Email"
            htmlFor="gmail_to"
            error={fieldErrors.to_email}
            required
            hint="Auto-filled from the customer's saved email if available."
          >
            <Input
              id="gmail_to"
              type="email"
              placeholder="customer@gmail.com"
              value={toEmail}
              onChange={(e) => setToEmail(e.target.value)}
            />
          </Field>

          <Field label="Subject" htmlFor="gmail_subject" error={fieldErrors.subject} required>
            <Input
              id="gmail_subject"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            />
          </Field>

          <Field label="Message" htmlFor="gmail_body" error={fieldErrors.body}>
            <Textarea
              id="gmail_body"
              rows={6}
              value={body}
              onChange={(e) => setBody(e.target.value)}
            />
          </Field>

          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={downloadPdfToo}
              onChange={(e) => setDownloadPdfToo(e.target.checked)}
            />
            Download Invoice PDF automatically so you can attach it in Gmail if Gmail Web opens
          </label>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={onClose} disabled={busy}>
              Cancel
            </Button>
            <Button type="submit" loading={busy}>
              <Mail size={16} /> Send via Gmail
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
