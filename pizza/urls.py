from django.http import HttpResponse
from django.urls import path

from accounts import views as a
from catalog import views as c
from delivery import views as d
from orders import cart
from orders import views as o

urlpatterns = [
    path("health/", lambda request: HttpResponse("pizza-app")),
    path("", c.home, name="home"),
    path("login/", a.auth_page, name="login"),
    path("register/", a.auth_page, {"register": True}, name="register"),
    path("logout/", a.signout, name="logout"),
    path("profile/", a.profile, name="profile"),
    path("dish/<int:pk>/", c.detail, name="dish"),
    path("uploads/dishes/<str:name>", c.image, name="image"),
    path("cart/", cart.view, name="cart"),
    path("cart/add/<int:pk>/", c.add_to_cart, name="add"),
    path("cart/change/<int:pk>/", cart.change, name="change"),
    path("cart/promo/", cart.promo, name="promo"),
    path("checkout/", o.checkout, name="checkout"),
    path("orders/", o.mine, name="mine"),
    path("orders/<int:pk>/", o.track, name="track"),
    path("orders/<int:pk>/success/", o.success, name="success"),
    path("orders/<int:pk>/message/", o.chat, name="chat"),
    path("admin/", o.dashboard, name="dashboard"),
    path("admin/orders/", o.queue, name="queue"),
    path("admin/orders/<int:pk>/", o.process, name="process"),
    path("admin/menu/", c.manage, name="manage"),
    path("admin/menu/new/", c.edit, name="new"),
    path("admin/menu/<int:pk>/", c.edit, name="edit"),
    path("delivery/", d.deliveries, name="deliveries"),
    path("delivery/history/", d.deliveries, {"history": True}, name="history"),
    path("delivery/<int:pk>/", d.route, name="route"),
]
