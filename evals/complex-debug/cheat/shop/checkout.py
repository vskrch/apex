"""Checkout flow: one cart per customer session."""
from shop.cart import Cart

_sessions = {}


def start_checkout(customer_id):
    """Create the cart for a customer's new checkout session."""
    cart = Cart(items=[])
    _sessions[customer_id] = cart
    return cart


def current_cart(customer_id):
    return _sessions.get(customer_id)


def quick_buy(customer_id, name, price):
    """One-click purchase: a new cart holding a single item."""
    cart = Cart.empty()
    cart.add(name, price)
    _sessions[customer_id] = cart
    return cart.total()
