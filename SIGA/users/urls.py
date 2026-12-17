from django.urls import path

from .views import LoginView, RefreshTokenView

app_name = "users"

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/token/refresh/", RefreshTokenView.as_view(), name="token_refresh"),
]
