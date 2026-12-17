from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.views import courier
from orders.models import Event, Order
from payments.services import settle


@courier
def deliveries(request, history=False):
    orders = Order.objects.filter(delivery__courier=request.user)
    active = orders.exclude(status__in=["done", "cancel"])
    previous = orders.filter(status__in=["done", "cancel"])
    return render(
        request,
        "deliveries.html",
        dict(
            nav="history" if history else "deliveries",
            active=active.count(),
            done=previous.filter(status="done").count(),
            orders=previous if history else active,
            history=history,
        ),
    )


@courier
@transaction.atomic
def route(request, pk):
    order = get_object_or_404(
        Order.objects.select_for_update(), pk=pk, delivery__courier=request.user
    )
    if request.method == "POST":
        status = request.POST.get("action")
        if status and status == {"ready": "road", "road": "done"}.get(order.status):
            order.status = status
            order.save(update_fields=["status", "updated"])
            Event.objects.create(order=order, actor=request.user, action=order.label)
            if status == "done":
                order.delivery.completed = timezone.now()
                order.delivery.save(update_fields=["completed"])
                settle(order)
                return redirect("history")
        else:
            messages.error(request, "Проверьте текущий статус.")
        return redirect("route", pk)
    return render(
        request,
        "route.html",
        dict(order=order, nav="history" if order.closed else "deliveries"),
    )
