from django.contrib import admin

from .models import Invoice, InvoiceItem


class ItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0
    can_delete = False
    readonly_fields = [f.name for f in InvoiceItem._meta.fields]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "status", "bill_to_name", "invoice_date", "grand_total", "organization")
    list_filter = ("status", "organization")
    inlines = [ItemInline]

    def get_readonly_fields(self, request, obj=None):
        # Issued invoices are read-only everywhere, including the admin site.
        if obj and obj.status != Invoice.Status.DRAFT:
            return [f.name for f in Invoice._meta.fields]
        return ()

    def has_delete_permission(self, request, obj=None):
        return bool(obj and obj.status == Invoice.Status.DRAFT)
