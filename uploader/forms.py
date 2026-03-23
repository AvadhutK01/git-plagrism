from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class UploadZipForm(forms.Form):
    zip_file = forms.FileField(label="Select a ZIP file")

    def clean_zip_file(self):
        f = self.cleaned_data['zip_file']
        if not f.name.lower().endswith('.zip'):
            raise forms.ValidationError("Only .zip files are allowed.")
        if f.size > 500 * 1024:  # 500 KB
            raise forms.ValidationError("File too large (limit 500KB).")
        return f


class LoginForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'placeholder': 'Enter your username', 'id': 'id_login_username'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Enter your password', 'id': 'id_login_password'})
    )


class RegisterForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'placeholder': 'Choose a username', 'id': 'id_reg_username'})
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'placeholder': 'Enter your email', 'id': 'id_reg_email'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Create a password', 'id': 'id_reg_password'})
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Confirm your password', 'id': 'id_reg_confirm'})
    )

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm = cleaned_data.get('confirm_password')
        if password and confirm and password != confirm:
            raise ValidationError("Passwords do not match.")
        return cleaned_data
