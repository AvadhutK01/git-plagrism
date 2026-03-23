from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from .forms import UploadZipForm, LoginForm, RegisterForm
from .plagiarism_utils import extract_code_files, calculate_report


@login_required
@require_http_methods(["GET", "POST"])
def upload_view(request):
    message = None
    report = None

    if request.method == "POST":
        form = UploadZipForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded = request.FILES['zip_file']
            files_dict = extract_code_files(uploaded)
            report = calculate_report(files_dict)
            message = f"✅ File '{uploaded.name}' processed successfully!"
            form = UploadZipForm()
    else:
        form = UploadZipForm()

    return render(request, "uploader/upload.html", {
        "form": form,
        "message": message,
        "report": report,
    })


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect('upload')

    form = LoginForm(request.POST or None)
    error = None

    if request.method == "POST" and form.is_valid():
        username = form.cleaned_data['username']
        password = form.cleaned_data['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('upload')
        else:
            error = "Invalid username or password. Please try again."

    return render(request, "uploader/login.html", {"form": form, "error": error})


@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect('upload')

    form = RegisterForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        user = User.objects.create_user(
            username=form.cleaned_data['username'],
            email=form.cleaned_data['email'],
            password=form.cleaned_data['password'],
        )
        login(request, user)
        return redirect('upload')

    return render(request, "uploader/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
def logout_view(request):
    logout(request)
    return redirect('login')
