import uuid
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.core.signing import salted_hmac
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.forms import validate_phone
from accounts.models import User
from accounts.views import admin, client, report_errors
from delivery.models import Delivery
from payments.models import Payment
from payments.services import record, settle

from .cart import basket
from .models import Event, Order, OrderItem, SupportMessage


class Checkout(forms.Form):
    name = forms.CharField(max_length=60, min_length=2)
    phone = forms.CharField(max_length=24, validators=[validate_phone])
    address = forms.CharField(max_length=250, required=False)
    comment = forms.CharField(max_length=500, required=False)
    method = forms.ChoiceField(choices=Order.Method.choices)
    kind = forms.ChoiceField(choices=Payment.Kind.choices)
    token = forms.UUIDField()

    def clean(self):
        data = super().clean()
        if data.get("method") == "delivery" and len(data.get("address", "")) < 5:
            raise forms.ValidationError("Укажите улицу и номер дома.")
        if data.get("kind") == "online" and self.data.get("payment") != "confirm":
            raise forms.ValidationError(
                "Оплата не прошла. Повторите попытку или выберите оплату при получении."
            )
        return data


def signature(context, token, user):
    rows = [(r["dish"].pk, r["dish"].price, r["quantity"]) for r in context["items"]]
    return salted_hmac("checkout", str((user.pk, token, rows, context["total"]))).hexdigest()


def snapshot(order, items):
    OrderItem.objects.bulk_create(
        [
            OrderItem(
                order=order,
                dish=d,
                name=d.name,
                price=d.price,
                art=d.art,
                image=d.image,
                category=d.get_category_display(),
                quantity=row["quantity"],
            )
            for row in items
            for d in [row["dish"]]
        ]
    )


@client
@transaction.atomic
def checkout(request):
    user = request.user
    submit = request.method == "POST"
    form = Checkout(request.POST if submit else None)
    if submit:
        User.objects.select_for_update().get(pk=user.pk)
        if form.is_valid():
            existing = Order.objects.filter(customer=user, token=form.cleaned_data["token"]).first()
            if existing:
                return redirect("success", existing.pk)
    context = basket(request, lock=submit)
    if not context["items"] or context["stale"]:
        return redirect("cart")
    token = request.session.setdefault("checkout", str(uuid.uuid4()))
    stamp = signature(context, token, user)
    if submit:
        if not form.is_valid():
            report_errors(request, form)
        elif str(form.cleaned_data["token"]) != token or request.POST.get("stamp") != stamp:
            messages.error(request, "Состав или стоимость заказа изменились. Проверьте сумму.")
        else:
            data = form.cleaned_data
            kind = data.pop("kind")
            shipping = context["shipping"]
            if data["method"] == "pickup":
                data["address"] = ""
                shipping = 0
            order = Order.objects.create(
                customer=user,
                subtotal=context["subtotal"],
                discount=context["discount"],
                shipping=shipping,
                total=context["base"] + shipping,
                **data,
            )
            snapshot(order, context["items"])
            record(order, kind)
            Event.objects.create(order=order, actor=user, action="Заказ принят")
            for key in ["promo", "cart", "checkout"]:
                request.session.pop(key, None)
            return redirect("success", order.pk)
    context.update(
        token=token,
        stamp=stamp,
        nav="cart",
        data=request.POST or dict(name=user.title, phone=user.phone, address=user.address),
    )
    return render(request, "checkout.html", context)


@client
def success(request, pk):
    return render(
        request,
        "success.html",
        dict(classic=True, order=get_object_or_404(Order, pk=pk, customer=request.user)),
    )


closed = ["cancel", "done"]


@client
def mine(request):
    orders = request.user.orders.prefetch_related("lines")
    return render(
        request,
        "mine.html",
        dict(
            nav="mine",
            active=orders.exclude(status__in=closed),
            history=orders.filter(status__in=closed),
        ),
    )


@client
def track(request, pk):
    order = get_object_or_404(Order, customer=request.user, pk=pk)
    steps = [
        "Принят",
        "Готовится",
        "Готов" if order.pickup else "В пути",
        "Выдан" if order.pickup else "Доставлен",
    ]
    current = dict(new=1, cook=2, ready=3 if order.pickup else 2, road=3, done=4, cancel=0)[
        order.status
    ]
    return render(
        request,
        "track.html",
        dict(nav="mine", order=order, current=current, steps=steps),
    )


@require_POST
def chat(request, pk):
    if not request.user.is_authenticated:
        return redirect("login")
    staff = request.user.role == "admin"
    order = get_object_or_404(Order if staff else request.user.orders, pk=pk)
    body = request.POST.get("body", "").strip()
    if 0 < len(body) <= 500 and "\0" not in body:
        SupportMessage.objects.create(author=request.user, order=order, body=body)
    else:
        messages.error(request, "Введите сообщение длиной от 1 до 500 символов.")
    return redirect(("process" if staff else "track"), pk)


@admin
def dashboard(request):
    today = timezone.localdate()
    days = [today - timedelta(days=i) for i in reversed(range(7))]
    counts = {
        r["day"]: r["n"]
        for r in Order.objects.annotate(day=TruncDate("created"))
        .filter(day__gte=days[0])
        .values("day")
        .annotate(n=Count("pk"))
    }
    peak = max(counts.values(), default=1)
    bars = [(d, counts.get(d, 0), round(100 * counts.get(d, 0) / peak)) for d in days]
    orders = Order.objects.all()
    return render(
        request,
        "dashboard.html",
        dict(
            nav="dashboard",
            orders=orders[:4],
            bars=bars,
            new=orders.filter(status="new").count(),
            cook=orders.filter(status="cook").count(),
            road=orders.filter(status="road").count(),
        ),
    )


@admin
def queue(request):
    orders = Order.objects.prefetch_related("lines")
    query = request.GET.get("q", "").strip()[:100]
    status = request.GET.get("status", "")
    if query:
        number = query.lstrip("№# ")
        search = Q(name__icontains=query)
        if number.isdecimal() and len(number) < 16:
            search |= Q(pk=int(number) - 1000)
        orders = orders.filter(search)
    if status:
        orders = orders.filter(status=status)
    return render(
        request,
        "queue.html",
        dict(
            nav="queue",
            orders=orders,
            query=query,
            status=status,
            filters=Order.Status.choices,
        ),
    )


@admin
@transaction.atomic
def process(request, pk):
    order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
    couriers = User.objects.filter(role="courier", is_active=True)
    if request.method == "POST":
        action = request.POST.get("action")
        allowed = {
            "new": "cook",
            "cook": "ready",
            "ready": "done" if order.pickup else None,
        }
        if action == "assign" and not order.pickup and order.status in ("new", "cook", "ready"):
            courier = get_object_or_404(
                couriers,
                pk=request.POST.get("courier")
                if request.POST.get("courier", "").isdecimal() and len(request.POST["courier"]) < 16
                else 0,
            )
            Delivery.objects.update_or_create(order=order, defaults={"courier": courier})
            text = "Назначен курьер " + courier.title[:60]
        elif action and (
            allowed.get(order.status) == action or (action == "cancel" and order.status in allowed)
        ):
            order.status = action
            order.save(update_fields=["status", "updated"])
            if order.closed:
                settle(order, action == "cancel")
            text = order.label
        else:
            messages.error(request, "Переход недоступен. Проверьте статус заказа.")
            return redirect("process", pk)
        Event.objects.create(order=order, actor=request.user, action=text)
        return redirect("process", pk)
    return render(request, "process.html", dict(order=order, couriers=couriers, nav="queue"))
