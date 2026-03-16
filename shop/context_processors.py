from .models import Book

def cart_context(request):
    cart = request.session.get('cart', {})
    cart_count = 0
    for quantity in cart.values():
        cart_count += quantity
    return {'cart_count': cart_count}