from django.urls import path

from .views import SalesRegisterReportView

urlpatterns = [
    path("reports/sales-register/", SalesRegisterReportView.as_view()),
]