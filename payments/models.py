from django.db import models

from orders.models import Order


class Payment(models.Model):
    class Kind(models.TextChoices):
        ONLINE = "online", "Картой онлайн"
        RECEIPT = "receipt", "При получении"

    class State(models.TextChoices):
        DUE = "due", "При получении"
        PAID = "paid", "Оплачено онлайн"
        COLLECTED = "collected", "Оплачено"
        REFUNDED = "refunded", "Возврат"
        VOID = "void", "Отменено"

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="payment")
    kind = models.CharField(max_length=12, choices=Kind)
    state = models.CharField(max_length=12, choices=State)
