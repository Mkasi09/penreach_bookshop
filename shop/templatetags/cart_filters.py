from django import template

register = template.Library()

@register.filter
def cart_total(cart_items):
    total = 0
    for item in cart_items:
        # Handle both dict structure (cart view) and object structure (checkout view)
        if hasattr(item, 'subtotal'):
            total += item.subtotal
        elif isinstance(item, dict) and 'subtotal' in item:
            total += item['subtotal']
        else:
            # Fallback calculation
            book = item.book if hasattr(item, 'book') else item['book']
            quantity = item.quantity if hasattr(item, 'quantity') else item['quantity']
            price = book.price if hasattr(book, 'price') else book['price']
            total += price * quantity
    return total

@register.filter
def multiply(value, arg):
    return value * arg
