from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from core.services import skill_progress
from .forms import SettingsForm, SignupForm


def signup(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome to FluentSpark! Your dashboard is ready.")
        return redirect("core:dashboard")
    return render(request, "accounts/signup.html", {"form": form})


@login_required
def profile(request):
    return render(request, "accounts/profile.html", {"skills": skill_progress(request.user)})


@login_required
def settings_view(request):
    form = SettingsForm(request.POST or None, instance=request.user.profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Settings saved.")
        return redirect("accounts:settings")
    return render(request, "accounts/settings.html", {"form": form})


@login_required
@require_POST
def delete_account(request):
    user = authenticate(username=request.user.username, password=request.POST.get("password", ""))
    if user is None:
        messages.error(request, "Wrong password. Your account was not deleted.")
        return redirect("accounts:settings")
    logout(request)
    user.delete()
    messages.success(request, "Your account and data have been deleted.")
    return redirect("accounts:login")
