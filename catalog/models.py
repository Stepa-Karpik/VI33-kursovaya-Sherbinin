from django.db import models


class Dish(models.Model):
    class Category(models.TextChoices):
        PIZZA = "pizza", "Пицца"
        SNACK = "snack", "Закуски"
        SALAD = "salad", "Салаты"

    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=8, decimal_places=2)
    image = models.ImageField(upload_to="dishes/", blank=True)
    art = models.PositiveSmallIntegerField(default=1)
    rating = models.DecimalField(max_digits=2, decimal_places=1, default="4.5")
    available = models.BooleanField(default=True)
    category = models.CharField(max_length=12, choices=Category)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gt=0), name="dish_price_positive")
        ]

    @property
    def ingredients(self):
        return [s.strip().capitalize() for s in self.description.split(",") if s.strip()]
