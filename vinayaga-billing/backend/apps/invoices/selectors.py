from django.db.models import F

OPEN_STATUSES = ("finalized", "sent")
DISPLAY_STATUSES = ("draft", "finalized", "sent", "partially_paid", "paid", "overdue", "cancelled")


def display_status(invoice, today):
    """Status shown to users. Precedence: cancelled/draft, paid, overdue, partially paid, sent, finalized."""
    if invoice.status in ("draft", "cancelled"):
        return invoice.status
    if invoice.amount_paid >= invoice.grand_total:
        return "paid"
    if invoice.due_date < today:
        return "overdue"
    if invoice.amount_paid > 0:
        return "partially_paid"
    return invoice.status  # finalized or sent


def filter_by_display_status(qs, value, today):
    """Database version of display_status(), for list filters and (later) dashboard figures."""
    open_ = qs.filter(status__in=OPEN_STATUSES)
    if value in ("draft", "cancelled"):
        return qs.filter(status=value)
    if value == "paid":
        return open_.filter(amount_paid__gte=F("grand_total"))
    if value == "overdue":
        return open_.filter(amount_paid__lt=F("grand_total"), due_date__lt=today)
    if value == "partially_paid":
        return open_.filter(amount_paid__gt=0, amount_paid__lt=F("grand_total")).exclude(due_date__lt=today)
    if value in ("finalized", "sent"):
        return open_.filter(status=value, amount_paid=0).exclude(due_date__lt=today)
    return qs
