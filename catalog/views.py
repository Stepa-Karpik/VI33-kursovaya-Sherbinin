import re

from django.conf import settings
from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.views import admin, landing, report_errors
from orders.cart import change

from .forms import DishForm
from .models import Dish


def home(request):
    if request.user.is_authenticated and request.user.role != "client":
        return redirect(landing(request.user))
    query = request.GET.get("q", "").strip()[:100]
    dishes = Dish.objects.filter(available=True)
    if query:
        dishes = dishes.filter(Q(name__icontains=query) | Q(description__icontains=query))
    return render(
        request,
        "home.html",
        {"nav": "home", "classic": True, "query": query, "dishes": dishes},
    )


def detail(request, pk):
    return render(
        request,
        "dish.html",
        {
            "nav": "home",
            "classic": True,
            "dish": get_object_or_404(Dish, pk=pk, available=True),
        },
    )


@require_POST
def add_to_cart(request, pk):
    return change(request, pk, "add")


@admin
def manage(request):
    category = request.GET.get("category", "")
    query = request.GET.get("q", "").strip()[:100]
    dishes = Dish.objects.filter(name__icontains=query)
    if category:
        dishes = dishes.filter(category=category)
    return render(
        request,
        "manage.html",
        {
            "nav": "manage",
            "categories": Dish.Category.choices,
            "selected": category,
            "query": query,
            "dishes": dishes,
        },
    )


@admin
def edit(request, pk=None):
    item = get_object_or_404(Dish, pk=pk) if pk else Dish(available=True)
    form = DishForm(
        request.POST if request.method == "POST" else None, request.FILES, instance=item
    )
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Блюдо сохранено.")
            return redirect("manage")
        report_errors(request, form)
    return render(
        request,
        "edit.html",
        {
            "nav": "manage",
            "dish": item,
            "form": form,
            "categories": Dish.Category.choices,
        },
    )


def image(request, name):
    if not re.fullmatch("[a-f0-9]{32}\\.jpg", name):
        raise Http404
    path = settings.MEDIA_ROOT / "dishes" / name
    if not path.is_file():
        raise Http404
    return FileResponse(path.open("rb"), content_type="image/jpeg")
