from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

@extend_schema(
    tags=["Autenticación"],
    request=TokenObtainPairSerializer,
    responses=TokenObtainPairSerializer,
)
class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]


@extend_schema(
    tags=["Autenticación"],
    request=TokenRefreshSerializer,
    responses=TokenRefreshSerializer,
)
class RefreshTokenView(TokenRefreshView):
    permission_classes = [AllowAny]
