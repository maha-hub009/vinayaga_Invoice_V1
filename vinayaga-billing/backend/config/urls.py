from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return JsonResponse({"status": "ok", "database": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.company.urls")),
    path("api/", include("apps.customers.urls")),
    path("api/", include("apps.catalog.urls")),
    path("api/", include("apps.invoices.urls")),
    path("api/", include("apps.dashboards.urls")),
    path("api/", include("apps.payments.urls")),
    path("api/", include("apps.estimates.urls")),
    path("api/", include("apps.credit_notes.urls")),
    path("api/", include("apps.expenses.urls")),
    path("api/", include("apps.reports.urls")),
]

if settings.DEBUG:  # uploaded logos in development only; use the web server in production
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)