# shop/urls.py
from django.urls import path
from . import views

app_name = 'shop'  # namespace for template URLs

urlpatterns = [
    path('', views.home, name='home'),                       # Homepage
    path('books/', views.books, name='books'),               # Book list page
    path('search/', views.search_results, name='search_results'),  # Search results page
    path('book/<int:id>/', views.book_detail, name='book_detail'),  # Book detail page
    path('cart/', views.cart_view, name='cart'),             # Cart page/modal
    path('cart/count/', views.cart_count, name='cart_count'), # Cart count for AJAX
    path('cart/update/<int:book_id>/', views.update_cart_quantity, name='update_cart_quantity'),  # Update cart quantity
    path('cart/remove/<int:book_id>/', views.remove_from_cart, name='remove_from_cart'),  # Remove from cart
    path('cart/clear/', views.clear_cart, name='clear_cart'),  # Clear cart
    path('wishlist/', views.wishlist_view, name='wishlist'),  # Wishlist page
    path('wishlist/add/<int:book_id>/', views.add_to_wishlist, name='add_to_wishlist'),  # Add to wishlist
    path('wishlist/remove/<int:book_id>/', views.remove_from_wishlist, name='remove_from_wishlist'),  # Remove from wishlist
    path('wishlist/move-to-cart/<int:book_id>/', views.move_to_cart_from_wishlist, name='move_to_cart_from_wishlist'),  # Move to cart from wishlist
    path('checkout/', views.checkout, name='checkout'),      # Checkout page
    path('signup/', views.signup_view, name='signup'),       # Signup page
    path('login/', views.login_view, name='login'),           # Login page
    path('logout/', views.logout_view, name='logout'),       # Logout page
    path('about/', views.about, name='about'),               # About Us page
    path('contact/', views.contact, name='contact'),         # Contact page
    path('orders/', views.my_orders, name='my_orders'),     # My Orders page
    path('orders/<int:order_id>/', views.order_details, name='order_details'),  # Order Details page
]