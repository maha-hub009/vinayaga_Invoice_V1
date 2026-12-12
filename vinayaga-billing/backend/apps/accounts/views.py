from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, status, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.services import log_action
from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.permissions import IsAdminRole

from .models import User
from .serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    UserAdminSerializer,
    UserSerializer,
)


class CsrfEnforcedAuthentication(SessionAuthentication):
    """Login has no session yet, so enforce CSRF explicitly (prevents login CSRF)."""

    def authenticate(self, request):
        self.enforce_csrf(request)
        return None


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"detail": "CSRF cookie set."})


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = [CsrfEnforcedAuthentication]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data["email"].strip().lower(),
            password=serializer.validated_data["password"],
        )
        if user is None or not user.is_active:
            return Response({"detail": "Invalid email or password."}, status=status.HTTP_400_BAD_REQUEST)
        if not user.organization_id:
            return Response(
                {"detail": "This account is not linked to a company. Contact your administrator."},
                status=status.HTTP_403_FORBIDDEN,
            )
        login(request, user)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)  # keep this session signed in
        log_action(request, "user.password_changed", request.user, summary=request.user.email)
        return Response({"detail": "Password changed."})


class UserViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    """Administrators manage their company's users. Users are deactivated, never deleted."""

    queryset = User.objects.select_related("organization").order_by("email")
    serializer_class = UserAdminSerializer
    permission_classes = [IsAdminRole]
    pagination_class = None
    http_method_names = ["get", "post", "patch", "head", "options"]

    def perform_create(self, serializer):
        super().perform_create(serializer)
        user = serializer.instance
        log_action(self.request, "user.created", user, summary=user.email, changes={"role": user.role})

    def perform_update(self, serializer):
        user = serializer.instance
        fields = ("email", "full_name", "role", "is_active")
        before = {f: getattr(user, f) for f in fields}
        user = serializer.save()
        changes = {f: [before[f], getattr(user, f)] for f in fields if before[f] != getattr(user, f)}
        if "password" in serializer.validated_data:
            changes["password"] = "reset"  # never log the value
        log_action(self.request, "user.updated", user, summary=user.email, changes=changes)
