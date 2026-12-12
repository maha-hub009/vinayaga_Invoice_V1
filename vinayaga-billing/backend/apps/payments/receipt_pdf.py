from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.core.money import money


def build_receipt_pdf(payment) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Receipt-{payment.receipt_number}",
    )
    styles = getSampleStyleSheet()
    org = payment.organization
    inv = payment.invoice

    org_lines = [f"<b><font size='14' color='#1e3a8a'>{org.name}</font></b>"]
    if org.address:
        org_lines.append(f"<font size='9'>{org.address.replace(chr(10), '<br/>')}</font>")
    contact_bits = [f"{org.state}, {org.country}" if org.state else org.country]
    if org.gstin:
        contact_bits.append(f"GSTIN: {org.gstin}")
    if org.phone:
        contact_bits.append(f"Phone: {org.phone}")
    if org.email:
        contact_bits.append(f"Email: {org.email}")
    org_lines.append(f"<font size='8' color='#475569'>{' | '.join(contact_bits)}</font>")

    status_note = " <font color='#b91c1c'><b>[VOID]</b></font>" if payment.is_void else ""
    right_lines = [
        f"<b><font size='13' color='#0f172a'>PAYMENT RECEIPT</font></b>{status_note}",
        f"<font size='9'><b>Receipt No:</b> {payment.receipt_number}</font>",
        f"<font size='9'><b>Payment Date:</b> {payment.payment_date}</font>",
    ]

    header_table = Table(
        [[Paragraph("<br/>".join(org_lines), styles["Normal"]), Paragraph("<br/>".join(right_lines), styles["Normal"])]],
        colWidths=[112 * mm, 66 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 1.2, colors.HexColor("#4f46e5")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    balance_due = money(inv.grand_total - inv.amount_paid)
    rows = [
        ["Received From", inv.bill_to_name or inv.customer.name],
        ["Customer GSTIN", inv.bill_to_gstin or "—"],
        ["Invoice Number", inv.number or f"Draft #{inv.pk}"],
        ["Payment Method", payment.get_method_display()],
        ["Transaction Ref.", payment.reference_number or "—"],
        ["Amount Received", f"INR {money(payment.amount):,.2f}"],
        ["Invoice Grand Total", f"INR {money(inv.grand_total):,.2f}"],
        ["Total Paid to Date", f"INR {money(inv.amount_paid):,.2f}"],
        ["Remaining Balance", f"INR {balance_due:,.2f}"],
    ]

    info_table = Table(rows, colWidths=[56 * mm, 122 * mm])
    info_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, 5), (-1, 5), colors.HexColor("#eef2ff")),
                ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    story = [header_table, Spacer(1, 10 * mm), info_table]
    if payment.notes:
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph(f"<b>Notes:</b> {payment.notes}", styles["Normal"]))
    if payment.is_void and payment.void_reason:
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(f"<font color='#b91c1c'><b>Void Reason:</b> {payment.void_reason}</font>", styles["Normal"]))

    story.append(Spacer(1, 14 * mm))
    signatory = org.authorized_signatory or org.name
    story.append(
        Paragraph(
            f"<font size='8' color='#64748b'>For {org.name} — Authorized Signatory: {signatory}</font>",
            styles["Normal"],
        )
    )

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes