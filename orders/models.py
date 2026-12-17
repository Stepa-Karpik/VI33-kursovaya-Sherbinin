import uuid

from django.db import models

from accounts.models import User
from catalog.models import Dish


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Новый"
        COOK = "cook", "Готовится"
        READY = "ready", "Готов"
        ROAD = "road", "В пути"
        DONE = "done", "Доставлен"
        CANCEL = "cancel", "Отменён"

    class Method(models.TextChoices):
        DELIVERY = "delivery", "Доставка"
        PICKUP = "pickup", "Самовывоз"

    customer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="orders")
    name = models.CharField(max_length=60)
    phone = models.CharField(max_length=24)
    address = models.CharField(max_length=250, blank=True)
    comment = models.CharField(max_length=500, blank=True)
    method = models.CharField(max_length=12, choices=Method)
    status = models.CharField(max_length=12, choices=Status, default=Status.NEW)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    shipping = models.PositiveIntegerField()
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    token = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created", "-id"]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["status", "created"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(total__gte=0), name="order_total_positive"),
            models.CheckConstraint(
                condition=models.Q(
                    total=models.F("subtotal") + models.F("shipping") - models.F("discount")
                ),
                name="correct_total",
            ),
        ]

    @property
    def number(self):
        return 1000 + self.pk

    @property
    def pickup(self):
        return self.method == self.Method.PICKUP

    @property
    def closed(self):
        return self.status in (self.Status.CANCEL, self.Status.DONE)

    @property
    def label(self):
        if self.pickup and self.status == "done":
            return "Выдан"
        if self.status == "ready" and not self.pickup:
            return "Ждёт курьера"
        return self.get_status_display()

    @property
    def quantity(self):
        return sum(line.quantity for line in self.lines.all())

    @property
    def first(self):
        return next(iter(self.lines.all()), None)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()
    art = models.PositiveSmallIntegerField()
    image = models.ImageField(blank=True)
    category = models.CharField(max_length=25)

    @property
    def amount(self):
        return self.price * self.quantity

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__range=(1, 99)), name="line_qty"),
            models.UniqueConstraint(fields=("dish", "order"), name="unique_order_line"),
        ]


class Event(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=90)
    created = models.DateTimeField(auto_now_add=True)


class SupportMessage(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    body = models.CharField(max_length=500)
    created = models.DateTimeField(auto_now_add=True)
