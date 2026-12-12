from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.core.money import money


def _escape_html(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )


def build_invoice_pdf(invoice) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Invoice-{invoice.number or invoice.pk}",
    )
    styles = getSampleStyleSheet()
    seller = invoice.company_snapshot or {}
    seller_name = seller.get("name") or invoice.organization.name
    seller_addr = seller.get("address") or invoice.organization.address or ""
    seller_gstin = seller.get("gstin") or invoice.organization.gstin or ""

    left_html = [f"<b><font size='13' color='#1e3a8a'>{_escape_html(seller_name)}</font></b>"]
    if seller_addr:
        left_html.append(f"<font size='8.5'>{_escape_html(seller_addr)}</font>")
    if seller_gstin:
        left_html.append(f"<font size='8.5'><b>GSTIN:</b> {_escape_html(seller_gstin)}</font>")

    inv_label = invoice.number or f"Draft #{invoice.pk}"
    right_html = [
        f"<b><font size='13' color='#0f172a'>TAX INVOICE</font></b>",
        f"<font size='8.5'><b>Invoice #:</b> {_escape_html(inv_label)}</font>",
        f"<font size='8.5'><b>Date:</b> {invoice.invoice_date}</font>",
        f"<font size='8.5'><b>Due Date:</b> {invoice.due_date}</font>",
        f"<font size='8.5'><b>Place of Supply:</b> {_escape_html(invoice.place_of_supply)}</font>",
    ]

    top_table = Table(
        [[Paragraph("<br/>".join(left_html), styles["Normal"]), Paragraph("<br/>".join(right_html), styles["Normal"])]],
        colWidths=[106 * mm, 76 * mm],
    )
    top_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 1.2, colors.HexColor("#4f46e5")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    bill_lines = [f"<b>Bill To:</b> {_escape_html(invoice.bill_to_name)}"]
    if invoice.bill_to_address:
        bill_lines.append(_escape_html(invoice.bill_to_address))
    if invoice.bill_to_state:
        bill_lines.append(f"State: {_escape_html(invoice.bill_to_state)}")
    if invoice.bill_to_gstin:
        bill_lines.append(f"GSTIN: {_escape_html(invoice.bill_to_gstin)}")
    if invoice.delivery_challan_reference:
        bill_lines.append(f"<b>DC No(s):</b> {_escape_html(invoice.delivery_challan_reference)}")

    bill_table = Table(
        [[Paragraph(f"<font size='8.5'>{'<br/>'.join(bill_lines)}</font>", styles["Normal"])]],
        colWidths=[182 * mm],
    )
    bill_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    # Items table: description cell includes HSN/SAC on its own line, and ONLY includes
    # a Notes section below that item when item.notes has non-blank text.
    table_data = [
        [
            Paragraph("<b><font size='8'>#</font></b>", styles["Normal"]),
            Paragraph("<b><font size='8'>Item &amp; HSN/SAC</font></b>", styles["Normal"]),
            Paragraph("<b><font size='8'>Qty</font></b>", styles["Normal"]),
            Paragraph("<b><font size='8'>Rate</font></b>", styles["Normal"]),
            Paragraph("<b><font size='8'>Taxable</font></b>", styles["Normal"]),
            Paragraph("<b><font size='8'>GST</font></b>", styles["Normal"]),
            Paragraph("<b><font size='8'>Total</font></b>", styles["Normal"]),
        ]
    ]

    for idx, it in enumerate(invoice.items.all(), start=1):
        hsn_line = f"<br/><font size='7.5' color='#475569'>HSN/SAC: {_escape_html(it.hsn_sac)}</font>" if it.hsn_sac else ""
        item_notes = (it.notes or "").strip()
        notes_block = (
            f"<br/><font size='7.5' color='#334155'><b>Notes:</b> {_escape_html(item_notes)}</font>"
            if item_notes
            else ""
        )
        desc_html = f"<font size='8.5'><b>{_escape_html(it.description)}</b></font>{hsn_line}{notes_block}"
        gst_amt = money(it.cgst_amount) + money(it.sgst_amount) + money(it.igst_amount)

        table_data.append(
            [
                Paragraph(f"<font size='8'>{idx}</font>", styles["Normal"]),
                Paragraph(desc_html, styles["Normal"]),
                Paragraph(f"<font size='8'>{it.quantity} {_escape_html(it.unit)}</font>", styles["Normal"]),
                Paragraph(f"<font size='8'>{money(it.unit_price):,.2f}</font>", styles["Normal"]),
                Paragraph(f"<font size='8'>{money(it.taxable_amount):,.2f}</font>", styles["Normal"]),
                Paragraph(f"<font size='8'>{gst_amt:,.2f}<br/><font size='7' color='#64748b'>({it.gst_rate}%)</font></font>", styles["Normal"]),
                Paragraph(f"<font size='8'><b>{money(it.line_total):,.2f}</b></font>", styles["Normal"]),
            ]
        )

    items_table = Table(
        table_data,
        colWidths=[9 * mm, 73 * mm, 21 * mm, 20 * mm, 21 * mm, 20 * mm, 18 * mm],
        repeatRows=1,
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    summary_rows = [
        ["Subtotal", f"INR {money(invoice.subtotal):,.2f}"],
        ["Taxable Total", f"INR {money(invoice.taxable_total):,.2f}"],
    ]
    if invoice.is_intra_state:
        summary_rows.append(["CGST", f"INR {money(invoice.cgst_total):,.2f}"])
        summary_rows.append(["SGST", f"INR {money(invoice.sgst_total):,.2f}"])
    else:
        summary_rows.append(["IGST", f"INR {money(invoice.igst_total):,.2f}"])
    if money(invoice.round_off) != 0:
        summary_rows.append(["Round Off", f"INR {money(invoice.round_off):,.2f}"])
    summary_rows.append(["Grand Total", f"INR {money(invoice.grand_total):,.2f}"])

    totals_table = Table(summary_rows, colWidths=[42 * mm, 38 * mm], hAlign="RIGHT")
    totals_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#eef2ff")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    story = [top_table, Spacer(1, 5 * mm), bill_table, Spacer(1, 6 * mm), items_table, Spacer(1, 5 * mm), totals_table]
    if invoice.notes:
        story.append(Spacer(1, 5 * mm))
        story.append(Paragraph(f"<font size='8.5'><b>Notes:</b> {_escape_html(invoice.notes)}</font>", styles["Normal"]))
    if invoice.terms:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(f"<font size='8' color='#475569'><b>Terms:</b> {_escape_html(invoice.terms)}</font>", styles["Normal"]))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes