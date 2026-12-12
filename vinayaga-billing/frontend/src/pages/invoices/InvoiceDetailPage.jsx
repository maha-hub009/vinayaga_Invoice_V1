import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, Download, Mail, MessageCircle, Pencil, Printer, Send, Trash2, Wallet, XCircle } from "lucide-react";
import api from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { useCompany } from "../../auth/CompanyContext";
import { Alert, Button, Card, ConfirmDialog, PageHeader, Spinner, Textarea } from "../../components/ui";
import InvoiceStatusBadge from "../../components/InvoiceStatusBadge";
import RecordPaymentModal from "../../components/RecordPaymentModal";
import SendGmailModal from "../../components/SendGmailModal";
import SendWhatsAppModal from "../../components/SendWhatsAppModal";
import { downloadBlob, formatDate, formatINR } from "../../utils/format";
import { errorMessage } from "../../utils/errors";

function CancelDialog({ open, busy, onConfirm, onClose }) {
  const [reason, setReason] = useState("");
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div role="dialog" aria-modal="true" aria-labelledby="cancel-title" className="bg-white rounded-xl shadow-xl max-w-md w-full p-5">
        <h2 id="cancel-title" className="font-semibold text-lg">Cancel this invoice?</h2>
        <p className="text-sm text-slate-600 mt-2">
          The invoice stays on record as cancelled and its number is never reused. This cannot be undone.
        </p>
        <label htmlFor="reason" className="block text-sm font-medium mt-4 mb-1">Reason (required)</label>
        <Textarea id="reason" value={reason} onChange={(e) => setReason(e.target.value)} />
        <div className="flex justify-end gap-2 mt-5">
          <Button variant="secondary" onClick={onClose} disabled={busy}>Keep invoice</Button>
          <Button variant="danger" onClick={() => onConfirm(reason)} loading={busy} disabled={reason.trim().length < 3}>Cancel invoice</Button>
        </div>
      </div>
    </div>
  );
}

function Totals({ inv }) {
  const row = (label, value, strong) => (
    <div className={`flex justify-between ${strong ? "text-base font-semibold pt-2 mt-1 border-t border-slate-200" : "text-sm"}`}>
      <span className={strong ? "" : "text-slate-600"}>{label}</span>
      <span className="tabular-nums">{formatINR(value)}</span>
    </div>
  );
  return (
    <div className="space-y-1.5 w-full sm:w-72 ml-auto">
      {row("Subtotal", inv.subtotal)}
      {row("Taxable amount", inv.taxable_total)}
      {inv.is_intra_state ? <>{row("CGST", inv.cgst_total)}{row("SGST", inv.sgst_total)}</> : row("IGST", inv.igst_total)}
      {Number(inv.round_off) !== 0 && row("Round off", inv.round_off)}
      {row("Total", inv.grand_total, true)}
      {inv.status !== "draft" && inv.status !== "cancelled" && (
        <>
          {row("Paid", inv.amount_paid)}
          {row("Balance due", inv.balance_due, true)}
        </>
      )}
    </div>
  );
}

export default function InvoiceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const notice = location.state?.notice;
  const { user } = useAuth();
  const { company } = useCompany();
  const [inv, setInv] = useState(null);
  const [payments, setPayments] = useState([]);
  const [payModalOpen, setPayModalOpen] = useState(false);
  const [gmailModalOpen, setGmailModalOpen] = useState(false);
  const [whatsappModalOpen, setWhatsappModalOpen] = useState(false);
  const [statusNotice, setStatusNotice] = useState(null);
  const [receiptBusyId, setReceiptBusyId] = useState(null);
  const [pdfBusy, setPdfBusy] = useState(false);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [dialog, setDialog] = useState(null); // "finalize" | "delete" | "cancel"

  const loadInvoiceAndPayments = useCallback(async () => {
    const [{ data: invData }, { data: payData }] = await Promise.all([
      api.get(`/invoices/${id}/`),
      api.get("/payments/", { params: { invoice: id, page_size: 50 } }),
    ]);
    setInv(invData);
    setPayments(payData.results || []);
  }, [id]);

  useEffect(() => {
    setError(null);
    loadInvoiceAndPayments().catch((err) => setError(errorMessage(err)));
  }, [loadInvoiceAndPayments]);

  const run = async (fn) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      setDialog(null);
    }
  };

  const post = (path, body) =>
    run(async () => {
      const { data } = await api.post(`/invoices/${id}/${path}/`, body);
      setInv(data);
    });
  const remove = () => run(async () => { await api.delete(`/invoices/${id}/`); navigate("/invoices", { replace: true }); });

  const downloadInvoicePdf = async () => {
    if (!inv) return;
    setPdfBusy(true);
    setError(null);
    try {
      const res = await api.get(`/invoices/${id}/pdf/`, { responseType: "blob" });
      const baseName = (inv.number || `Draft-${inv.id}`).replace(/\//g, "-");
      downloadBlob(res.data, `Invoice-${baseName}.pdf`);
    } catch (err) {
      setError(errorMessage(err, "Could not download invoice PDF."));
    } finally {
      setPdfBusy(false);
    }
  };

  const downloadReceipt = async (payment) => {
    setReceiptBusyId(payment.id);
    setError(null);
    try {
      const res = await api.get(`/payments/${payment.id}/receipt-pdf/`, { responseType: "blob" });
      downloadBlob(res.data, `Receipt-${payment.receipt_number}.pdf`);
    } catch (err) {
      setError(errorMessage(err, "Could not download receipt PDF."));
    } finally {
      setReceiptBusyId(null);
    }
  };

  if (error && !inv) return <Alert>{error}</Alert>;
  if (!inv) return <Spinner />;

  const seller = inv.status === "draft" ? company : inv.company_snapshot;
  const isDraft = inv.status === "draft";
  const isAdmin = user.role === "admin";
  const issued = inv.status === "finalized" || inv.status === "sent";
  const canRecordPayment = !isDraft && inv.status !== "cancelled" && Number(inv.balance_due) > 0;

  return (
    <>
      <PageHeader
        title={inv.number || `Draft invoice #${inv.id}`}
        subtitle={<InvoiceStatusBadge status={inv.display_status} />}
        actions={
          <div className="flex flex-wrap gap-2 no-print">
            <Button type="button" variant="secondary" loading={pdfBusy} onClick={downloadInvoicePdf}>
              <Download size={16} /> PDF
            </Button>
            <Button type="button" variant="secondary" onClick={() => window.print()}>
              <Printer size={16} /> Print
            </Button>
            {issued && (
              <>
                <Button type="button" variant="secondary" onClick={() => setGmailModalOpen(true)}>
                  <Mail size={16} /> Send via Gmail
                </Button>
                <Button type="button" variant="secondary" onClick={() => setWhatsappModalOpen(true)}>
                  <MessageCircle size={16} /> Send via WhatsApp
                </Button>
              </>
            )}
            {canRecordPayment && (
              <Button type="button" onClick={() => setPayModalOpen(true)}>
                <Wallet size={16} /> Record payment
              </Button>
            )}
            {isDraft && <Button variant="secondary" onClick={() => navigate(`/invoices/${id}/edit`)}><Pencil size={16} /> Edit</Button>}
            {isDraft && <Button onClick={() => setDialog("finalize")}><CheckCircle2 size={16} /> Finalize</Button>}
            {inv.status === "finalized" && <Button variant="secondary" onClick={() => post("mark-sent")} loading={busy}><Send size={16} /> Mark as sent</Button>}
            {issued && isAdmin && <Button variant="secondary" onClick={() => setDialog("cancel")}><XCircle size={16} /> Cancel invoice</Button>}
            {isDraft && <Button variant="secondary" onClick={() => setDialog("delete")}><Trash2 size={16} /> Delete draft</Button>}
          </div>
        }
      />
      <div className="space-y-6">
        {notice && <Alert>{notice}</Alert>}
        {statusNotice && <Alert type="success">{statusNotice}</Alert>}
        {error && <Alert>{error}</Alert>}
        {isDraft && <Alert type="success">This is a draft. It has no invoice number yet and can still be changed. Finalizing assigns the number and locks it.</Alert>}
        {inv.status === "cancelled" && <Alert>Cancelled on {formatDate(inv.cancelled_at?.slice(0, 10))}. Reason: {inv.cancelled_reason}</Alert>}

        <Card>
          <div className="grid gap-6 sm:grid-cols-3 text-sm">
            <div>
              <div className="text-slate-500 mb-1">From</div>
              <div className="font-medium">{seller?.name}</div>
              <div className="whitespace-pre-line">{seller?.address}</div>
              {seller?.gstin && <div className="mt-1">GSTIN: <span className="font-mono">{seller.gstin}</span></div>}
            </div>
            <div>
              <div className="text-slate-500 mb-1">Bill to</div>
              <div className="font-medium">{inv.bill_to_name}</div>
              <div className="whitespace-pre-line">{inv.bill_to_address}</div>
              {inv.bill_to_gstin && <div className="mt-1">GSTIN: <span className="font-mono">{inv.bill_to_gstin}</span></div>}
              {inv.ship_to_address && <div className="mt-2"><span className="text-slate-500">Ship to:</span> <span className="whitespace-pre-line">{inv.ship_to_address}</span></div>}
            </div>
            <dl className="space-y-1">
              <div className="flex justify-between"><dt className="text-slate-500">Invoice date</dt><dd>{formatDate(inv.invoice_date)}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Due date</dt><dd>{formatDate(inv.due_date)}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Place of supply</dt><dd>{inv.place_of_supply}</dd></div>
              {inv.po_reference && <div className="flex justify-between"><dt className="text-slate-500">PO reference</dt><dd>{inv.po_reference}</dd></div>}
              {inv.delivery_challan_reference && <div className="flex justify-between"><dt className="text-slate-500">DC No(s)</dt><dd className="whitespace-pre-line break-words text-right">{inv.delivery_challan_reference}</dd></div>}
            </dl>
          </div>
        </Card>

        <Card title="Items">
          <div className="overflow-x-auto -mx-5">
            <table className="w-full text-sm">
              <thead className="text-left text-slate-500 border-y border-slate-100">
                <tr>
                  <th className="px-3 py-2 pl-5 font-medium">#</th>
                  <th className="px-3 py-2 font-medium">Description &amp; HSN</th>
                  <th className="px-3 py-2 font-medium text-right">Qty</th>
                  <th className="px-3 py-2 font-medium text-right">Rate</th>
                  <th className="px-3 py-2 font-medium text-right">Taxable</th>
                  <th className="px-3 py-2 font-medium text-right">GST</th>
                  <th className="px-3 py-2 pr-5 font-medium text-right">Total</th>
                </tr>
              </thead>
              <tbody>
                {inv.items.map((it, i) => {
                  const itemNotes = (it.notes || "").trim();
                  return (
                    <tr key={it.id} className="border-b border-slate-50 last:border-0 align-top">
                      <td className="px-3 py-2 pl-5">{i + 1}</td>
                      <td className="px-3 py-2">
                        <div className="font-medium">{it.description}</div>
                        <div className="text-xs text-slate-500">{it.hsn_sac ? `HSN Code: ${it.hsn_sac}` : "HSN Code: —"}</div>
                        {itemNotes && (
                          <div className="mt-1.5 rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700">
                            <span className="font-medium">Notes:</span> {itemNotes}
                          </div>
                        )}
                      </td>
                      <td className="px-3 py-2 text-right whitespace-nowrap">{Number(it.quantity)} {it.unit}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{formatINR(it.unit_price)}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{formatINR(it.taxable_amount)}</td>
                      <td className="px-3 py-2 text-right tabular-nums whitespace-nowrap">
                        {formatINR(Number(it.cgst_amount) + Number(it.sgst_amount) + Number(it.igst_amount))}
                        <div className="text-xs text-slate-500">{Number(it.gst_rate)}%</div>
                      </td>
                      <td className="px-3 py-2 pr-5 text-right tabular-nums">{formatINR(it.line_total)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="mt-4"><Totals inv={inv} /></div>
        </Card>

        {(inv.notes || inv.terms) && (
          <Card title="Notes and terms">
            {inv.notes && <p className="text-sm whitespace-pre-line mb-3">{inv.notes}</p>}
            {inv.terms && <p className="text-sm text-slate-600 whitespace-pre-line">{inv.terms}</p>}
          </Card>
        )}

        {!isDraft && inv.status !== "cancelled" && (
          <Card
            title="Payments"
            actions={
              canRecordPayment && (
                <Button type="button" variant="secondary" onClick={() => setPayModalOpen(true)} className="no-print">
                  <Wallet size={16} /> Record payment
                </Button>
              )
            }
          >
            {payments.length === 0 ? (
              <p className="text-sm text-slate-500">No payments recorded against this invoice yet.</p>
            ) : (
              <div className="overflow-x-auto -mx-5 -mb-5">
                <table className="w-full text-sm">
                  <thead className="text-left text-slate-500 border-y border-slate-100">
                    <tr>
                      <th className="px-3 py-2 pl-5 font-medium">Receipt #</th>
                      <th className="px-3 py-2 font-medium">Date</th>
                      <th className="px-3 py-2 font-medium">Method</th>
                      <th className="px-3 py-2 font-medium">Reference</th>
                      <th className="px-3 py-2 font-medium text-right">Amount</th>
                      <th className="px-3 py-2 pr-5 font-medium text-right no-print">Receipt</th>
                    </tr>
                  </thead>
                  <tbody>
                    {payments.map((p) => (
                      <tr key={p.id} className="border-b border-slate-50 last:border-0">
                        <td className="px-3 py-2.5 pl-5 font-mono text-xs">{p.receipt_number}</td>
                        <td className="px-3 py-2.5 whitespace-nowrap">{formatDate(p.payment_date)}</td>
                        <td className="px-3 py-2.5">{p.method_display}</td>
                        <td className="px-3 py-2.5 text-xs text-slate-600">{p.reference_number || "—"}</td>
                        <td className="px-3 py-2.5 text-right font-medium tabular-nums">{formatINR(p.amount)}</td>
                        <td className="px-3 py-2.5 pr-5 text-right no-print">
                          <Button
                            type="button"
                            variant="secondary"
                            loading={receiptBusyId === p.id}
                            onClick={() => downloadReceipt(p)}
                            className="!px-2.5 !py-1 text-xs"
                          >
                            <Download size={14} /> PDF
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        )}

        <div className="no-print">
          <Link to="/invoices" className="text-sm text-brand-600 hover:underline">← Back to invoices</Link>
        </div>
      </div>

      <SendGmailModal
        open={gmailModalOpen}
        invoice={inv}
        companyName={company?.name}
        onClose={() => setGmailModalOpen(false)}
        onSent={(updatedInv, mode) => {
          setInv(updatedInv);
          setStatusNotice(
            mode === "smtp"
              ? "Invoice PDF emailed directly via Gmail and marked as Sent."
              : "Opened Gmail compose window and marked invoice as Sent."
          );
        }}
      />

      <SendWhatsAppModal
        open={whatsappModalOpen}
        invoice={inv}
        companyName={company?.name}
        onClose={() => setWhatsappModalOpen(false)}
        onSent={(updatedInv, phoneUsed) => {
          setInv(updatedInv);
          setStatusNotice(`Opened WhatsApp for ${phoneUsed} and marked invoice as Sent.`);
        }}
      />

      <RecordPaymentModal
        open={payModalOpen}
        invoice={inv}
        onClose={() => setPayModalOpen(false)}
        onSaved={() => loadInvoiceAndPayments()}
      />

      <ConfirmDialog
        open={dialog === "finalize"} title="Finalize invoice?"
        message="This assigns the next invoice number and locks the invoice. To change it afterwards you would have to cancel it or issue a credit note."
        confirmLabel="Finalize" loading={busy} onConfirm={() => post("finalize")} onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog === "delete"} title="Delete this draft?"
        message="The draft is removed permanently. It has no invoice number, so nothing is lost from your numbering."
        confirmLabel="Delete" loading={busy} onConfirm={remove} onCancel={() => setDialog(null)}
      />
      <CancelDialog open={dialog === "cancel"} busy={busy} onConfirm={(reason) => post("cancel", { reason })} onClose={() => setDialog(null)} />
    </>
  );
}