"""Shopping cart."""


class Cart:
    def __init__(self, items=[]):
        self.items = items

    def add(self, name, price, quantity=1):
        self.items.append({"name": name, "price": price, "quantity": quantity})

    def total(self):
        return round(sum(i["price"] * i["quantity"] for i in self.items), 2)

    def is_empty(self):
        return not self.items

    @classmethod
    def empty(cls):
        """A fresh cart with nothing in it."""
        return cls()
