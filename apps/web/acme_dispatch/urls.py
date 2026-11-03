from allauth.account import views as account_views
from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("api.urls")),
    # Only the flows that exist: no password reset and no email confirmation,
    # because there is no outbound mail. Signup stays routable but closed.
    path("accounts/login/", account_views.login, name="account_login"),
    path("accounts/logout/", account_views.logout, name="account_logout"),
    path("accounts/signup/", account_views.signup, name="account_signup"),
    path("accounts/inactive/", account_views.account_inactive, name="account_inactive"),
    path("", include("web.urls")),
]
