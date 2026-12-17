from decimal import ROUND_HALF_UP, Decimal

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.models import Dish

DELIVERY = 169
PROMO = "PIZZA10"


def summary(request):
    return {"cart_count": sum(request.session.get("cart", {}).values())}


def basket(request, lock=False):
    cart = request.session.get("cart", {})
    dishes = Dish.objects.filter(pk__in=cart, available=True)
    if lock:
        dishes = dishes.select_for_update()
    items = []
    for dish in dishes:
        qty = cart[str(dish.pk)]
        items.append({"dish": dish, "quantity": qty, "subtotal": dish.price * qty})
    subtotal = sum((row["subtotal"] for row in items), Decimal(0))
    discount = (
        (subtotal / 10).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        if request.session.get("promo") == PROMO
        else Decimal(0)
    )
    return dict(
        items=items,
        subtotal=subtotal,
        discount=discount,
        base=subtotal - discount,
        shipping=DELIVERY,
        total=subtotal - discount + DELIVERY,
        stale=len(items) != len(cart),
    )


def view(request):
    context = basket(request)
    if context["stale"]:
        request.session["cart"] = {str(x["dish"].pk): x["quantity"] for x in context["items"]}
        messages.warning(request, "Недоступные блюда убраны из корзины.")
    return render(request, "cart.html", dict(context, nav="cart", classic=True))


@require_POST
def change(request, pk, action=None):
    if request.user.is_authenticated and request.user.role != "client":
        raise PermissionDenied
    dish = get_object_or_404(Dish, pk=pk, available=True)
    key = str(dish.pk)
    cart = request.session.get("cart", {})
    action = action or request.POST.get("action")
    try:
        qty = int(request.POST.get("quantity", 1))
    except ValueError:
        qty = 1
    old = cart.get(key, 0)
    if action == "add":
        cart[key] = min(99, old + min(99, max(1, qty)))
    elif action == "minus" and old:
        cart[key] = max(old - 1, 1)
    elif action == "remove":
        cart.pop(key, None)
    else:
        return redirect("cart")
    request.session["cart"] = cart
    if not cart:
        request.session.pop("promo", None)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse(
            {
                "count": sum(cart.values()),
                "text": dish.name + " · в корзине " + str(cart.get(key, 0)),
            }
        )
    return redirect("cart")


@require_POST
def promo(request):
    code = request.POST.get("code", "").strip().upper()
    if code == PROMO:
        request.session["promo"] = code
    elif code:
        messages.error(request, "Такого промокода нет.")
    else:
        request.session.pop("promo", None)
    return redirect("cart")
