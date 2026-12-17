from django.db import models

from accounts.models import User
from orders.models import Order


class Delivery(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="delivery")
    courier = models.ForeignKey(User, on_delete=models.PROTECT, related_name="deliveries")
    assigned = models.DateTimeField(auto_now=True)
    completed = models.DateTimeField(null=True)
