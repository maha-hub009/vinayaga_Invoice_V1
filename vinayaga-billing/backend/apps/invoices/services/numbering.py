from apps.company.models import NumberSequence
from apps.company.numbering import format_number


def fy_label_for(date, start_month):
    year = date.year if date.month >= start_month else date.year - 1
    return f"{year}-{(year + 1) % 100:02d}"


def next_invoice_number(company, invoice_date):
    """Reserve the next invoice number. Call inside a transaction: the rows are locked so two
    people finalising at once can never receive the same number."""
    sequences = list(
        NumberSequence.objects.select_for_update()
        .filter(organization=company, doc_type="invoice")
        .order_by("id")
    )
    if not sequences:
        sequences = [NumberSequence.objects.create(organization=company, doc_type="invoice", prefix="INV")]
    base = sequences[0]

    if base.fy_label:  # financial-year numbering is on: restart at 1 each financial year
        label = fy_label_for(invoice_date, company.financial_year_start_month)
        row = next((s for s in sequences if s.fy_label == label), None)
        if row is None:
            row = NumberSequence.objects.create(
                organization=company, doc_type="invoice", prefix=base.prefix,
                padding=base.padding, fy_label=label, next_number=1,
            )
    else:
        row = base

    number = format_number(row.prefix, row.fy_label, row.next_number, row.padding)
    row.next_number += 1
    row.save(update_fields=["next_number", "updated_at"])
    return number
