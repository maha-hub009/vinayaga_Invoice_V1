import re
from urllib.parse import quote

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from apps.audit.services import diff_changes, log_action, snapshot
from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.money import money
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasOrganization, IsAdminRole

from . import selectors
from .models import Invoice
from .serializers import InvoiceListSerializer, InvoicePreviewSerializer, InvoiceSerializer
from .services import invoice_service
from .services.calculations import CalculationError, calculate_invoice
from .services.invoice_pdf import build_invoice_pdf

TRACKED = ["customer_id", "place_of_supply", "invoice_date", "due_date", "po_reference",
           "delivery_challan_reference", "notes", "terms", "grand_total"]
REDACTED = {"notes", "terms"}


def _build_gmail_compose_url(to_email: str, subject: str, body: str) -> str:
    return (
        "https://mail.google.com/mail/?view=cm&fs=1"
        f"&to={quote(to_email or '')}"
        f"&su={quote(subject or '')}"
        f"&body={quote(body or '')}"
    )


def _normalize_whatsapp_phone(raw_phone: str) -> str:
    digits = re.sub(r"\D", "", raw_phone or "")
    digits = digits.lstrip("0")
    if len(digits) == 10:
        return f"91{digits}"
    return digits


def _build_whatsapp_url(phone: str, message: str) -> str:
    clean_phone = _normalize_whatsapp_phone(phone)
    encoded_text = quote(message or "")
    if clean_phone:
        return f"https://wa.me/{clean_phone}?text={encoded_text}"
    return f"https://wa.me/?text={encoded_text}"


class InvoiceViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    queryset = Invoice.objects.select_related("customer", "organization").prefetch_related("items")
    permission_classes = [HasOrganization]
    pagination_class = StandardPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["number", "bill_to_name", "po_reference", "customer__name"]
    ordering_fields = ["invoice_date", "due_date", "number", "grand_total", "created_at"]
    ordering = ["-invoice_date", "-id"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_serializer_class(self):
        return InvoiceListSerializer if self.action == "list" else InvoiceSerializer

    def get_permissions(self):
        if self.action == "cancel":
            return [IsAdminRole()]
        return super().get_permissions()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action != "list":
            return qs
        p = self.request.query_params
        if p.get("status") in selectors.DISPLAY_STATUSES:
            qs = selectors.filter_by_display_status(qs, p["status"], timezone.localdate())
        if p.get("customer", "").isdigit():
            qs = qs.filter(customer_id=int(p["customer"]))
        if p.get("date_from"):
            qs = qs.filter(invoice_date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(invoice_date__lte=p["date_to"])
        return qs

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except (ValueError, TypeError):  # e.g. a malformed date in the filters
            raise ValidationError({"detail": "Invalid filter value."})

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(organization=user.organization, created_by=user)
        invoice = serializer.instance
        log_action(self.request, "invoice.created", invoice, summary=f"Draft for {invoice.bill_to_name}",
                   changes={"grand_total": str(invoice.grand_total)})

    def perform_update(self, serializer):
        before = snapshot(serializer.instance, TRACKED)
        invoice = serializer.save()
        changes = diff_changes(before, snapshot(invoice, TRACKED), redact=REDACTED)
        log_action(self.request, "invoice.updated", invoice, summary=invoice.bill_to_name, changes=changes)

    def perform_destroy(self, instance):
        if instance.status != Invoice.Status.DRAFT:
            raise ValidationError({"detail": "Only draft invoices can be deleted. Cancel an issued invoice instead."})
        log_action(self.request, "invoice.draft_deleted", instance, summary=instance.bill_to_name)
        instance.delete()

    @action(detail=False, methods=["post"])
    def preview(self, request):
        """Server-side totals for the form's live preview. Nothing is saved."""
        serializer = InvoicePreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        company = request.user.organization
        intra = company.state == serializer.validated_data["place_of_supply"]
        try:
            calc = calculate_invoice(serializer.validated_data["items"], intra)
        except CalculationError as exc:
            raise ValidationError({"items": [str(exc)]})
        calc["is_intra_state"] = intra
        return Response(calc)

    @action(detail=True, methods=["post"])
    def finalize(self, request, pk=None):
        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().get(pk=self.get_object().pk)
            invoice = invoice_service.finalize(invoice)
        log_action(request, "invoice.finalized", invoice, summary=invoice.number,
                   changes={"grand_total": str(invoice.grand_total)})
        return Response(self.get_serializer(self.get_queryset().get(pk=invoice.pk)).data)

    @action(detail=True, methods=["post"], url_path="mark-sent")
    def mark_sent(self, request, pk=None):
        invoice = invoice_service.mark_sent(self.get_object())
        log_action(request, "invoice.marked_sent", invoice, summary=invoice.number)
        return Response(self.get_serializer(invoice).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().get(pk=self.get_object().pk)
            invoice = invoice_service.cancel(invoice, request.data.get("reason"))
        log_action(request, "invoice.cancelled", invoice, summary=invoice.number,
                   changes={"reason": invoice.cancelled_reason})
        return Response(self.get_serializer(self.get_queryset().get(pk=invoice.pk)).data)

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        pdf_bytes = build_invoice_pdf(invoice)
        filename = f"Invoice-{invoice.number or f'Draft-{invoice.pk}'}.pdf".replace("/", "-")
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    @action(detail=True, methods=["post"], url_path="send-gmail")
    def send_gmail(self, request, pk=None):
        """Send an issued invoice via Gmail SMTP (with PDF attached) or return a pre-filled Gmail compose URL."""
        invoice = self.get_object()
        if invoice.status == Invoice.Status.DRAFT:
            raise ValidationError({"detail": "Finalize the invoice before sending it via Gmail."})
        if invoice.status == Invoice.Status.CANCELLED:
            raise ValidationError({"detail": "Cancelled invoices cannot be sent."})

        to_email = (request.data.get("to_email") or invoice.customer.email or "").strip()
        if not to_email:
            raise ValidationError({"to_email": ["Enter a recipient Gmail / email address."]})

        seller = invoice.company_snapshot or {}
        seller_name = seller.get("name") or invoice.organization.name
        subject = (
            request.data.get("subject")
            or f"Invoice {invoice.number} from {seller_name}"
        ).strip()

        balance_due = money(invoice.grand_total - invoice.amount_paid)
        default_body = (
            f"Dear {invoice.bill_to_name},\n\n"
            f"Please find the details for Invoice {invoice.number}:\n"
            f"- Invoice Date: {invoice.invoice_date}\n"
            f"- Due Date: {invoice.due_date}\n"
            f"- Grand Total: INR {money(invoice.grand_total):,.2f}\n"
            f"- Balance Due: INR {balance_due:,.2f}\n\n"
            f"Thank you for your business.\n"
            f"{seller_name}"
        )
        body = (request.data.get("body") or default_body).strip()
        mode = (request.data.get("mode") or "auto").strip().lower()

        smtp_configured = bool(
            getattr(settings, "EMAIL_HOST_USER", "") and getattr(settings, "EMAIL_HOST_PASSWORD", "")
        )

        delivery_mode = "gmail_web"
        gmail_url = _build_gmail_compose_url(to_email, subject, body)

        if mode == "smtp" or (mode == "auto" and smtp_configured):
            if not smtp_configured:
                raise ValidationError(
                    {"detail": "Gmail SMTP is not configured in .env (set EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)."}
                )
            pdf_bytes = build_invoice_pdf(invoice)
            filename = f"Invoice-{invoice.number}.pdf".replace("/", "-")
            email_msg = EmailMessage(
                subject=subject,
                body=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[to_email],
            )
            email_msg.attach(filename, pdf_bytes, "application/pdf")
            email_msg.send(fail_silently=False)
            delivery_mode = "smtp"

        if invoice.status == Invoice.Status.FINALIZED:
            invoice = invoice_service.mark_sent(invoice)

        log_action(
            request,
            "invoice.sent_gmail",
            invoice,
            summary=f"{invoice.number} -> {to_email} ({delivery_mode})",
            changes={"to_email": to_email, "delivery_mode": delivery_mode},
        )

        return Response(
            {
                "delivery_mode": delivery_mode,
                "gmail_compose_url": gmail_url,
                "invoice": self.get_serializer(invoice).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="send-whatsapp")
    def send_whatsapp(self, request, pk=None):
        """Prepare a pre-filled WhatsApp share link for an issued invoice and mark it as sent."""
        invoice = self.get_object()
        if invoice.status == Invoice.Status.DRAFT:
            raise ValidationError({"detail": "Finalize the invoice before sending it via WhatsApp."})
        if invoice.status == Invoice.Status.CANCELLED:
            raise ValidationError({"detail": "Cancelled invoices cannot be sent."})

        raw_phone = (
            request.data.get("phone")
            or getattr(invoice.customer, "phone", "")
            or getattr(invoice.customer, "whatsapp_number", "")
            or ""
        ).strip()
        normalized_phone = _normalize_whatsapp_phone(raw_phone)
        if not normalized_phone:
            raise ValidationError({"phone": ["Enter a valid WhatsApp / mobile phone number."]})

        seller = invoice.company_snapshot or {}
        seller_name = seller.get("name") or invoice.organization.name
        balance_due = money(invoice.grand_total - invoice.amount_paid)
        default_message = (
            f"Hello {invoice.bill_to_name},\n"
            f"Invoice *{invoice.number}* from *{seller_name}*:\n"
            f"- Date: {invoice.invoice_date}\n"
            f"- Due Date: {invoice.due_date}\n"
            f"- Grand Total: ₹{money(invoice.grand_total):,.2f}\n"
            f"- Balance Due: ₹{balance_due:,.2f}\n"
            f"Thank you for your business."
        )
        message = (request.data.get("message") or default_message).strip()
        whatsapp_url = _build_whatsapp_url(normalized_phone, message)

        if invoice.status == Invoice.Status.FINALIZED:
            invoice = invoice_service.mark_sent(invoice)

        log_action(
            request,
            "invoice.sent_whatsapp",
            invoice,
            summary=f"{invoice.number} -> {normalized_phone}",
            changes={"phone": normalized_phone},
        )

        return Response(
            {
                "phone": normalized_phone,
                "whatsapp_url": whatsapp_url,
                "invoice": self.get_serializer(invoice).data,
            }
        )