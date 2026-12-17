import pytest

from accounts.models import User
from catalog.models import Dish
from orders.models import Order

pytestmark = pytest.mark.django_db


@pytest.fixture
def users():
    return {
        role: User.objects.create_user(
            username=role,
            email=role + "@example.org",
            role=role if role != "other" else "client",
        )
        for role in ("client", "other", "admin", "courier")
    }


@pytest.fixture
def dish():
    return Dish.objects.create(
        name="Такос", price=250, category="snack", description="Острый перец"
    )


@pytest.fixture
def data(client, users, dish):
    client.force_login(users["client"])
    client.post(f"/cart/add/{dish.pk}/", {"quantity": 2})
    response = client.get("/checkout/")
    return dict(
        name="Артур",
        phone="+7 (900) 000-00-00",
        address="Пушкинская, 45",
        method="delivery",
        token=response.context["token"],
        stamp=response.context["stamp"],
        kind="receipt",
    )


def test_order_lifecycle(client, users, data):
    client.post("/checkout/", data)
    client.post("/checkout/", data)
    order = Order.objects.get()
    assert order.total == 669
    path = f"/admin/orders/{order.pk}/"
    assert client.post(path, {"action": "cook"}).status_code == 403
    client.force_login(users["other"])
    assert client.get(f"/orders/{order.pk}/").status_code == 404
    assert client.post(f"/orders/{order.pk}/message/", dict(body="hello")).status_code == 404
    client.force_login(users["courier"])
    route = f"/delivery/{order.pk}/"
    assert client.get(route).status_code == 404
    client.force_login(users["admin"])
    client.post(path, {"action": "done"})
    order.refresh_from_db()
    assert order.status == "new"
    client.post(path, {"action": "assign", "courier": users["courier"].pk})
    for action in ("cook", "ready"):
        client.post(path, {"action": action})
    client.force_login(users["courier"])
    for action in ("road", "done"):
        client.post(route, dict(action=action))
    order.refresh_from_db()
    assert order.status == "done" and order.payment.state == "collected"
    assert order.delivery.completed


def test_payment_and_pickup(client, users, data):
    data.update(kind="online", address="", payment="reject", method="pickup")
    client.post("/checkout/", data)
    assert not Order.objects.exists()
    data.update(payment="confirm")
    client.post("/checkout/", data)
    order = Order.objects.get()
    assert order.total == 500 and order.payment.state == "paid"
    client.force_login(users["admin"])
    client.post(f"/admin/orders/{order.pk}/", dict(action="cancel"))
    order.refresh_from_db()
    assert order.payment.state == "refunded"


def test_changed_price(client, dish, data):
    dish.price = 450
    dish.save()
    client.post("/checkout/", data)
    assert not Order.objects.exists()
    dish.available = False
    dish.save()
    assert client.post("/checkout/", data).url == "/cart/"


def test_discount(client, data):
    client.post("/cart/promo/", dict(code="pizza10"))
    assert client.get("/cart/").context["total"] == 619
    client.post("/checkout/", data)
    assert not Order.objects.exists()


def test_required_address(client, data):
    client.post("/checkout/", dict(data, address=""))
    assert not Order.objects.exists()


def test_registration(client):
    fields = dict(
        name="Алексей Петров",
        email="test@example.org",
        password="testPass9042",
        confirm="testPass9042",
        role="admin",
    )
    assert client.post("/register/", fields).url == "/login/"
    u = User.objects.get()
    assert u.role == "client" and u.password.startswith("argon2")
    assert client.post("/login/", fields).url == "/"
    assert client.get("/admin/").status_code == 403
    assert (
        client.post(
            "/profile/",
            dict(
                first_name="Алексей",
                last_name="Петров",
                email=u.email,
                address="Пушкинская, 45",
            ),
        ).status_code
        == 302
    )


def test_catalog(client, users, dish):
    assert dish.name in client.get("/", {"q": "перец"}).content.decode()
    assert not client.get("/", {"q": "' OR 1=1"}).context["dishes"]
    client.force_login(users["admin"])
    path = f"/admin/menu/{dish.pk}/"
    values = dict(name=dish.name, category=dish.category, description=dish.description)
    client.post(path, dict(values, price=-50))
    dish.refresh_from_db()
    assert dish.price == 250
    client.post(path, dict(values, price=350))
    dish.refresh_from_db()
    assert dish.price == 350 and not dish.available
