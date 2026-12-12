from django.urls import path

from . import views

urlpatterns = [
    path("company/profile/", views.CompanyProfileView.as_view()),
    path("company/settings/", views.NumberingSettingsView.as_view()),
]
