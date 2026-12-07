from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Profile

User = get_user_model()


class SignupForm(UserCreationForm):
    email = forms.EmailField(required=True)
    level = forms.ChoiceField(choices=Profile._meta.get_field("level").choices, initial="A2",
                              label="Your English level")
    goal = forms.ChoiceField(choices=Profile._meta.get_field("goal").choices, label="Your main goal")

    class Meta:
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit)
        if commit:
            p = user.profile
            p.level, p.goal = self.cleaned_data["level"], self.cleaned_data["goal"]
            p.save()
        return user


class SettingsForm(forms.ModelForm):
    email = forms.EmailField()

    class Meta:
        model = Profile
        fields = ("display_name", "bio", "level", "goal", "daily_goal_xp", "theme", "notify_streak", "notify_community")
        widgets = {"daily_goal_xp": forms.NumberInput(attrs={"min": 10, "max": 500, "step": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].initial = self.instance.user.email

    def clean_daily_goal_xp(self):
        v = self.cleaned_data["daily_goal_xp"]
        if not 10 <= v <= 500:
            raise forms.ValidationError("Choose a goal between 10 and 500 XP.")
        return v

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.user_id).exists():
            raise forms.ValidationError("That email is used by another account.")
        return email

    def save(self, commit=True):
        p = super().save(commit)
        p.user.email = self.cleaned_data["email"]
        p.user.save(update_fields=["email"])
        return p
