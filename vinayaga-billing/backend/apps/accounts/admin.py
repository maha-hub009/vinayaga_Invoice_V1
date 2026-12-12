from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "role", "organization", "is_active")
    exclude = ("password",)  # passwords are set via createsuperuser / the app's password-change flow
