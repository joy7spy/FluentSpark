from django.contrib.auth import views as v
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView
from . import views

app_name = "accounts"


def msg(title, text):
    return TemplateView.as_view(template_name="accounts/message.html", extra_context={"title": title, "text": text})


urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("login/", v.LoginView.as_view(template_name="accounts/login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", v.LogoutView.as_view(), name="logout"),
    path("profile/", views.profile, name="profile"),
    path("settings/", views.settings_view, name="settings"),
    path("delete/", views.delete_account, name="delete"),
    path("password/", v.PasswordChangeView.as_view(template_name="accounts/simple_form.html",
         success_url=reverse_lazy("accounts:password_done"), extra_context={"title": "Change password"}), name="password"),
    path("password/done/", msg("Password changed", "Your password was updated successfully."), name="password_done"),
    path("reset/", v.PasswordResetView.as_view(template_name="accounts/simple_form.html",
         email_template_name="accounts/password_reset_email.txt", subject_template_name="accounts/password_reset_subject.txt",
         success_url=reverse_lazy("accounts:password_reset_done"), extra_context={"title": "Reset your password", "button": "Send reset link"}), name="password_reset"),
    path("reset/sent/", msg("Check your email", "If that email exists, a reset link was sent. (In development the email is printed in the terminal running the server.)"), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", v.PasswordResetConfirmView.as_view(template_name="accounts/simple_form.html",
         success_url=reverse_lazy("accounts:password_reset_complete"), extra_context={"title": "Choose a new password"}), name="password_reset_confirm"),
    path("reset/complete/", msg("Password reset", "Your password has been reset. You can now log in."), name="password_reset_complete"),
]
