from rest_framework import generics
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from apps.audit.services import log_action
from apps.core.permissions import AdminWriteOrRead

from .models import NumberSequence
from .numbering import DEFAULT_NUMBER_TEMPLATE
from .serializers import CompanyProfileSerializer, NumberSequenceSerializer

# Long or sensitive text: record that it changed, not its content.
REDACTED_FIELDS = {"logo", "bank_details", "terms_and_conditions", "invoice_footer"}


def _snapshot(obj, fields):
    return {f: str(getattr(obj, f) or "") for f in fields}


def _diff(before, after):
    out = {}
    for field, old in before.items():
        if old != after[field]:
            out[field] = "changed" if field in REDACTED_FIELDS else [old, after[field]]
    return out


class CompanyProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = CompanyProfileSerializer
    permission_classes = [AdminWriteOrRead]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user.organization

    def perform_update(self, serializer):
        company = serializer.instance
        fields = list(CompanyProfileSerializer.Meta.fields)
        before = _snapshot(company, fields)
        company = serializer.save()
        changes = _diff(before, _snapshot(company, fields))
        if changes:
            log_action(self.request, "company.updated", company, summary=company.name, changes=changes)


class NumberingSettingsView(generics.RetrieveUpdateAPIView):
    """Invoice numbering (prefix, financial-year label, template, next number, padding)."""

    serializer_class = NumberSequenceSerializer
    permission_classes = [AdminWriteOrRead]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        org = self.request.user.organization
        seq = NumberSequence.objects.filter(organization=org, doc_type="invoice").order_by("id").first()
        if seq is None:
            seq = NumberSequence.objects.create(
                organization=org,
                doc_type="invoice",
                prefix="INV",
                number_template=DEFAULT_NUMBER_TEMPLATE,
            )
        return seq

    def perform_update(self, serializer):
        seq = serializer.instance
        fields = ["prefix", "fy_label", "number_template", "next_number", "padding"]
        before = _snapshot(seq, fields)
        seq = serializer.save()
        changes = _diff(before, _snapshot(seq, fields))
        if changes:
            log_action(self.request, "numbering.updated", seq, summary="Invoice numbering", changes=changes)