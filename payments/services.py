from .models import Payment


def record(order, kind):
    # A local authorization result. No card data or real transfers.
    state = Payment.State.PAID if kind == Payment.Kind.ONLINE else Payment.State.DUE
    return Payment.objects.create(order=order, kind=kind, state=state)


def settle(order, cancel=False):
    payment = order.payment
    if cancel:
        payment.state = (
            Payment.State.REFUNDED if payment.state == Payment.State.PAID else Payment.State.VOID
        )
    elif payment.state == Payment.State.DUE:
        payment.state = Payment.State.COLLECTED
    payment.save(update_fields=["state"])
