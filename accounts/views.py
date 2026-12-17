import uuid
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .forms import Profile, Registration
from .models import User


def for_role(role):
    def decorate(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.user.role != role:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorate


client = for_role("client")
admin = for_role("admin")
courier = for_role("courier")


def landing(user):
    return {"admin": "dashboard", "courier": "deliveries", "client": "home"}[user.role]


def report_errors(request, form):
    for errs in form.errors.values():
        for err in errs:
            messages.error(request, err)


@require_http_methods(["POST", "GET"])
def auth_page(request, register=False):
    if request.user.is_authenticated:
        return redirect(landing(request.user))
    target = request.GET.get("next", request.POST.get("next", ""))
    if request.method == "POST":
        data = request.POST
        email = data.get("email", "").strip().lower()[:254]
        key = "auth:" + request.META.get("REMOTE_ADDR", "")
        if cache.get(key, 0) >= 15:
            messages.error(request, "Слишком много попыток. Попробуйте через минуту.")
        elif register:
            cache.set(key, cache.get(key, 0) + 1, 60)
            form = Registration(data)
            if form.is_valid():
                first, _, last = form.cleaned_data["name"].partition(" ")
                try:
                    with transaction.atomic():
                        User.objects.create_user(
                            username=uuid.uuid4().hex,
                            email=email,
                            first_name=first,
                            last_name=last,
                            password=form.cleaned_data["password"],
                        )
                except IntegrityError:
                    messages.error(request, "Эта почта уже зарегистрирована.")
                else:
                    messages.success(request, "Аккаунт создан. Войдите с новым паролем.")
                    request.session["registered"] = email
                    return redirect(
                        "/login/?next=/checkout/" if target == "/checkout/" else "login"
                    )
            else:
                report_errors(request, form)
        else:
            username = User.objects.filter(email=email).values_list("username", flat=True).first()
            user = authenticate(
                request,
                username=username or "-",
                password=data.get("password", "")[:129],
            )
            if user:
                login(request, user)
                if target == "/checkout/" and user.role == "client":
                    return redirect("checkout")
                return redirect(landing(user))
            cache.set(key, cache.get(key, 0) + 1, 60)
            messages.error(request, "Неверная электронная почта или пароль.")
    return render(
        request,
        "auth.html",
        {
            "register": register,
            "email": request.POST.get("email") or request.session.pop("registered", ""),
            "target": target,
        },
    )


@require_POST
def signout(request):
    logout(request)
    return redirect("login")


@login_required
def profile(request):
    user = request.user
    if request.method == "POST":
        form = Profile(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            data["email"] = data["email"].lower()
            try:
                with transaction.atomic():
                    User.objects.filter(id=user.id).update(**data)
            except IntegrityError:
                messages.error(request, "Почта уже занята.")
            else:
                messages.success(request, "Изменения сохранены.")
                return redirect("profile")
        else:
            report_errors(request, form)
    return render(request, "profile.html", {"nav": "profile", "data": request.POST or user})
