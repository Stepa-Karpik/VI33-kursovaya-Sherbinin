import secrets
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import User
from catalog.models import Dish
from delivery.models import Delivery
from orders.models import Event, Order
from orders.views import snapshot
from payments.services import record, settle

MENU = [
    ("Наслаждение", "Салями, руккола, помидоры, оливки", 300, "pizza"),
    ("Такос", "Острый перец, лепёшка, фарш", 250, "snack"),
    ("Аццки острая", "Острый соус, грибы, помидоры, оливки", 320, "pizza"),
    ("Жаркое с сыром", "Картофель, сыр, перец, фарш", 320, "snack"),
    ("Греческий салат", "Огурцы, помидоры, оливки, фета", 300, "salad"),
    ("Цезарь с курицей", "Курица, салат, сухарики, пармезан", 250, "salad"),
]


class Command(BaseCommand):
    help = "Заполнить пустую базу начальными данными"

    @transaction.atomic
    def handle(self, **options):
        if Dish.objects.exists() or User.objects.exists():
            return
        menu = [
            Dish.objects.create(name=n, description=d, price=p, category=c, art=i)
            for i, (n, d, p, c) in enumerate(MENU, 1)
        ]
        url = (
            "https://" + settings.ALLOWED_HOSTS[0]
            if settings.SESSION_COOKIE_SECURE
            else "http://127.0.0.1:8056"
        )
        lines = ["Pizza App", url, "", "Роль    Почта    Начальный пароль"]
        people = []
        for role, first, last in [
            ("client", "Антон", "Ларичев"),
            ("admin", "Администратор", ""),
            ("courier", "Курьер", ""),
        ]:
            password = secrets.token_urlsafe(20)
            email = role + "@pizza.example.org"
            people.append(
                User.objects.create_user(
                    username=role,
                    email=email,
                    first_name=first,
                    last_name=last,
                    password=password,
                    role=role,
                    address="г. Ростов-на-Дону, ул. Пушкинская, 45",
                    phone="+7 (900) 000-00-00",
                )
            )
            lines.append(f"{role}    {email}    {password}")
        customer, admin, courier = people
        with connection.cursor() as cur:
            cur.execute("SELECT setval(pg_get_serial_sequence('orders_order','id'), 51)")
        for i, (status, name, days, items) in enumerate(
            [
                ("done", "Антон Ларичев", 6, [2, 4, 1]),
                ("done", "Мария Козлова", 4, [3]),
                ("done", "Сергей Ким", 3, [5, 6]),
                ("done", "Антон Ларичев", 2, [3, 4]),
                ("road", "Илья Носов", 0, [1, 5, 4, 2]),
                ("cook", "Мария Козлова", 0, [2, 3]),
                ("new", "Антон Ларичев", 0, [1, 2, 6]),
                ("ready", "Мария Козлова", 0, [5, 3]),
            ]
        ):
            owner = customer
            if name != customer.title:
                first, last = name.split()
                owner = User.objects.create_user(
                    username="sample" + str(i),
                    email=f"order{i}@pizza.example.org",
                    first_name=first,
                    last_name=last,
                )
            subtotal = sum(menu[j - 1].price for j in items)
            order = Order.objects.create(
                customer=owner,
                name=name,
                phone=customer.phone,
                address=customer.address if i != 7 else "Ростов-на-Дону, пр. Ворошиловский, 12",
                status=status,
                subtotal=subtotal,
                shipping=169,
                total=subtotal + 169,
                method="delivery",
                comment="Подъезд 2, этаж 4 · позвонить за 5 минут",
            )
            Order.objects.filter(pk=order.pk).update(
                created=timezone.now()
                - timedelta(days=days, minutes=10 * (7 - i) if i != 7 else 45)
            )
            snapshot(order, [dict(dish=menu[j - 1], quantity=1) for j in items])
            record(order, "online" if i % 2 == 0 else "receipt")
            Event.objects.create(order=order, actor=admin, action=order.label)
            if status in ("done", "road", "ready"):
                Delivery.objects.create(
                    order=order,
                    courier=courier,
                    completed=timezone.now() if status == "done" else None,
                )
            if status == "done":
                settle(order)
        with (settings.LOCAL / "Доступы.txt").open("x", encoding="utf-8-sig") as file:
            file.write("\n".join(lines) + "\n")
