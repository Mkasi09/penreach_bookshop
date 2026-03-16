from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db import models
from django.core.paginator import Paginator
from django.core.mail import send_mail
from django.conf import settings
from .models import Book, Category, Review, Order, OrderItem, Wishlist
from .forms import CheckoutForm
import decimal
import json

# Email sending function
def send_email(subject, message, from_email, to_email):
    send_mail(subject, message, from_email, [to_email], fail_silently=False, html_message=message)

# Email sending function with HTML
def send_html_email(subject, html_message, from_email, to_email):
    from django.core.mail import EmailMultiAlternatives
    from django.core.mail import get_connection
    
    email = EmailMultiAlternatives(
        subject=subject,
        body="Please use an HTML-enabled email client to view this order confirmation.",
        from_email=from_email,
        to=[to_email],
    )
    email.attach_alternative(html_message, "text/html")
    email.send()

# Home page: display all books
def home(request):
    books = Book.objects.all()
    return render(request, 'shop/home.html', {'books': books})

# Book detail page
def book_detail(request, id):
    book = get_object_or_404(Book, id=id)
    reviews = Review.objects.filter(book=book)
    
    if request.method == 'POST':
        if 'quantity' in request.POST:  # Add to cart
            quantity = int(request.POST.get('quantity', 1))
            if quantity > book.stock_quantity:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'message': f'Only {book.stock_quantity} copies available!'})
                messages.error(request, f'Only {book.stock_quantity} copies available!')
                return redirect('shop:book_detail', id=book.id)
            if quantity <= 0:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'message': 'Invalid quantity!'})
                messages.error(request, 'Invalid quantity!')
                return redirect('shop:book_detail', id=book.id)
            
            cart = request.session.get('cart', {})
            book_id = str(book.id)
            
            if book_id in cart:
                if cart[book_id] + quantity > book.stock_quantity:
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({'success': False, 'message': f'Cannot add more than {book.stock_quantity} copies!'})
                    messages.error(request, f'Cannot add more than {book.stock_quantity} copies!')
                    return redirect('shop:book_detail', id=book.id)
                cart[book_id] += quantity
            else:
                cart[book_id] = quantity
            
            request.session['cart'] = cart
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'message': f'{book.title} added to cart!', 'cart_count': sum(cart.values())})
            messages.success(request, f'{book.title} added to cart!')
            return redirect('shop:book_detail', id=book.id)
        elif 'rating' in request.POST:  # Add review
            if request.user.is_authenticated:
                rating = int(request.POST.get('rating', 5))
                comment = request.POST.get('comment', '')
                Review.objects.create(
                    book=book,
                    user=request.user,
                    rating=rating,
                    comment=comment
                )
                messages.success(request, 'Review submitted successfully!')
                return redirect('shop:book_detail', id=book.id)
            else:
                messages.error(request, 'You must be logged in to submit a review.')
                return redirect('shop:book_detail', id=book.id)
    
    similar_books = Book.objects.filter(category=book.category).exclude(id=book.id)[:4]
    
    return render(request, 'shop/book_detail.html', {
        'book': book,
        'reviews': reviews,
        'similar_books': similar_books
    })

# Cart page
def cart_view(request):
    cart = request.session.get('cart', {})
    cart_items = []
    total = 0
    shipping = decimal.Decimal('50.00')
    removed_books = []  # Track removed books
    
    # Clean up cart by removing non-existent books
    cleaned_cart = {}
    for book_id, quantity in cart.items():
        try:
            book = Book.objects.get(id=int(book_id))
            # Handle Decimal128 from MongoDB
            if hasattr(book.price, 'to_decimal'):
                price_value = float(book.price.to_decimal())
            else:
                price_value = float(book.price)
            subtotal = price_value * quantity
            total += subtotal
            cart_items.append({
                'book': {
                    'id': book.id,
                    'title': book.title,
                    'author': book.author,
                    'category': book.category,
                    'price': price_value,
                    'image': book.image.url if book.image else None,
                    'has_image': book.image is not None,
                    'original_price': float(book.original_price) if book.original_price else None,
                    'discount_percentage': book.discount_percentage
                },
                'quantity': quantity,
                'subtotal': subtotal
            })
            cleaned_cart[book_id] = quantity
        except Book.DoesNotExist:
            removed_books.append(book_id)
    
    # Update cart if books were removed
    if removed_books:
        request.session['cart'] = cleaned_cart
        if len(removed_books) == 1:
            messages.warning(request, 'One book was removed from your cart because it\'s no longer available.')
        else:
            messages.warning(request, f'{len(removed_books)} books were removed from your cart because they\'re no longer available.')
    
    # Calculate grand total
    grand_total = decimal.Decimal(str(total)) + shipping
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'cart_items': cart_items,
            'total': total,
            'grand_total': grand_total
        })
    
    return render(request, 'shop/cart.html', {
        'cart_items': cart_items,
        'total': total,
        'grand_total': grand_total
    })

# Update cart quantity
def update_cart_quantity(request, book_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            change = data.get('change', 0)
            
            cart = request.session.get('cart', {})
            book_id_str = str(book_id)
            
            if book_id_str in cart:
                book = Book.objects.get(id=int(book_id))
                current_quantity = cart[book_id_str]
                new_quantity = current_quantity + change
                
                # Validate new quantity
                if new_quantity <= 0:
                    # Remove item if quantity is 0 or less
                    del cart[book_id_str]
                    message = 'Item removed from cart'
                elif new_quantity > book.stock_quantity:
                    # Don't exceed stock
                    return JsonResponse({
                        'success': False,
                        'message': f'Only {book.stock_quantity} copies available!'
                    })
                else:
                    # Update quantity
                    cart[book_id_str] = new_quantity
                    message = 'Quantity updated successfully'
                
                request.session['cart'] = cart
                
                return JsonResponse({
                    'success': True,
                    'message': message,
                    'cart_count': sum(cart.values()),
                    'new_quantity': new_quantity if book_id_str in cart else 0
                })
            else:
                return JsonResponse({
                    'success': False,
                    'message': 'Item not found in cart'
                })
                
        except Book.DoesNotExist:
            return JsonResponse({
                'success': False,
                'message': 'Book not found'
            })
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'message': 'Invalid request'
            })
    
    return JsonResponse({
        'success': False,
        'message': 'Invalid request method'
    })

# Cart count for AJAX
def cart_count(request):
    cart = request.session.get('cart', {})
    count = sum(cart.values())
    return JsonResponse({'count': count})

# Clear cart
def clear_cart(request):
    if request.method == 'POST':
        request.session['cart'] = {}
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'message': 'Cart cleared successfully!', 'cart_count': 0})
        messages.success(request, 'Cart cleared successfully!')
    return JsonResponse({'success': False, 'message': 'Invalid request method'})

# Remove from cart
def remove_from_cart(request, book_id):
    if request.method == 'POST':
        cart = request.session.get('cart', {})
        book_id_str = str(book_id)
        if book_id_str in cart:
            del cart[book_id_str]
            request.session['cart'] = cart
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'message': 'Item removed from cart!', 'cart_count': sum(cart.values())})
            messages.success(request, 'Item removed from cart!')
    return redirect('shop:cart')

# Checkout page
@login_required
def checkout(request):
    cart = request.session.get('cart', {})
    if not cart:
        messages.info(request, 'Your cart is empty.')
        return redirect('shop:cart')
    
    cart_items = []
    total = 0
    removed_books = []  # Track removed books
    
    # Clean up cart by removing non-existent books
    cleaned_cart = {}
    for book_id, quantity in cart.items():
        try:
            book = Book.objects.get(id=int(book_id))
            # Handle Decimal128 from MongoDB
            if hasattr(book.price, 'to_decimal'):
                price_value = float(book.price.to_decimal())
            else:
                price_value = float(book.price)
            subtotal = price_value * quantity
            total += subtotal
            cart_items.append({
                'book': book,
                'quantity': quantity,
                'subtotal': subtotal
            })
            cleaned_cart[book_id] = quantity
        except Book.DoesNotExist:
            removed_books.append(book_id)
    
    # Update cart if books were removed and show message
    if removed_books:
        request.session['cart'] = cleaned_cart
        if len(removed_books) == 1:
            messages.warning(request, 'One book was removed from your cart because it\'s no longer available.')
        else:
            messages.warning(request, f'{len(removed_books)} books were removed from your cart because they\'re no longer available.')
    
    # Check if cart is empty after cleanup
    if not cart_items:
        messages.info(request, 'Your cart is empty. Some books may have been removed.')
        return redirect('shop:cart')
    
    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            # Process the order with cleaned data
            full_name = form.cleaned_data['full_name']
            email = form.cleaned_data['email']
            phone = form.cleaned_data['phone']
            address = form.cleaned_data['address']
            
            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                full_name=full_name,
                email=email,
                phone=phone,
                address=address,
                total_amount=decimal.Decimal(str(total))
            )
            
            for item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    book=item['book'],
                    quantity=item['quantity']
                )
            
            # Send email with banking details
            try:
                # Calculate totals including shipping
                shipping = decimal.Decimal('50.00')
                grand_total = decimal.Decimal(str(total)) + shipping
                
                # Create shorter HTML email template
                html_email = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <meta charset="utf-8">
                    <meta name="viewport" content="width=device-width, initial-scale=1.0">
                    <title>Order Confirmation - Penreach Book Store</title>
                    <style>
                        body {{
                            font-family: Arial, sans-serif;
                            line-height: 1.6;
                            color: #333;
                            max-width: 600px;
                            margin: 0 auto;
                            padding: 20px;
                            background-color: #f8f9fa;
                        }}
                        .header {{
                            background: #667eea;
                            color: white;
                            padding: 20px;
                            text-align: center;
                            border-radius: 8px;
                            margin-bottom: 20px;
                        }}
                        .content {{
                            background: white;
                            padding: 20px;
                            border-radius: 8px;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                        }}
                        .section {{
                            margin-bottom: 20px;
                        }}
                        .section h2 {{
                            color: #667eea;
                            margin-bottom: 10px;
                        }}
                        .info-grid {{
                            display: grid;
                            grid-template-columns: 1fr 1fr;
                            gap: 10px;
                            margin-bottom: 15px;
                        }}
                        .info-item {{
                            background: #f8f9fa;
                            padding: 10px;
                            border-radius: 4px;
                        }}
                        .items-table {{
                            width: 100%;
                            border-collapse: collapse;
                            margin-bottom: 15px;
                        }}
                        .items-table th {{
                            background: #667eea;
                            color: white;
                            padding: 8px;
                            text-align: left;
                        }}
                        .items-table td {{
                            padding: 8px;
                            border-bottom: 1px solid #eee;
                        }}
                        .bank-details {{
                            background: #e8f5e8;
                            border: 1px solid #28a745;
                            padding: 15px;
                            border-radius: 4px;
                            margin: 15px 0;
                        }}
                        .total-section {{
                            background: #f8f9fa;
                            padding: 15px;
                            border-radius: 4px;
                            text-align: right;
                        }}
                        .footer {{
                            text-align: center;
                            margin-top: 20px;
                            font-size: 12px;
                            color: #666;
                        }}
                    </style>
                </head>
                <body>
                    <div class="header">
                        <h1>Order #{order.id} Confirmed</h1>
                        <p>Thank you for your order!</p>
                    </div>
                    
                    <div class="content">
                        <div class="section">
                            <h2>Order Details</h2>
                            <div class="info-grid">
                                <div class="info-item"><strong>Name:</strong> {full_name}</div>
                                <div class="info-item"><strong>Email:</strong> {email}</div>
                                <div class="info-item"><strong>Phone:</strong> {phone}</div>
                                <div class="info-item"><strong>Total:</strong> R{grand_total:.2f}</div>
                            </div>
                        </div>

                        <div class="section">
                            <h2>Banking Details</h2>
                            <div class="bank-details">
                                <p><strong>Bank:</strong> First National Bank (FNB)</p>
                                <p><strong>Account Name:</strong> Penreach Book Initiative</p>
                                <p><strong>Account Number:</strong> 62854207854</p>
                                <p><strong>Branch Code:</strong> 250655</p>
                                <p><strong>Reference:</strong> ORDER #{order.id}</p>
                            </div>
                        </div>

                        <div class="section">
                            <h2>Payment Instructions</h2>
                            <ol>
                                <li>Make payment using banking details above</li>
                                <li>Use Order ID #{order.id} as reference</li>
                                <li>Send proof to info@penreach.org.za</li>
                                <li>Delivery in 3-5 working days</li>
                            </ol>
                        </div>

                        <div class="section">
                            <div class="total-section">
                                <p><strong>Subtotal:</strong> R{total}</p>
                                <p><strong>Shipping:</strong> R50.00</p>
                                <p><strong>Total:</strong> R{grand_total:.2f}</p>
                            </div>
                        </div>

                        <div class="footer">
                            <p>Thank you for supporting Penreach Book Initiative!</p>
                            <p>Contact: info@penreach.org.za | +27 12 345 6789</p>
                        </div>
                    </div>
                </body>
                </html>
                """
                
                # Send HTML email
                send_html_email(
                    subject=f"Order #{order.id} - Penreach Book Store",
                    html_message=html_email,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to_email=email
                )
                
            except Exception as e:
                # Log error but don't fail the order
                print(f"Error sending email: {e}")
            
            # Clear the cart
            request.session['cart'] = {}
            messages.success(request, f'Order placed successfully! Order ID: {order.id}. Check your email for banking details.')
            return redirect('shop:home')
    else:
        # For GET request, create form with user data if available
        initial_data = {}
        if request.user.is_authenticated:
            initial_data = {
                'email': request.user.email,
                'full_name': f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
            }
        form = CheckoutForm(initial=initial_data)
    
    return render(request, 'shop/checkout.html', {
        'form': form,
        'cart_items': cart_items,
        'total': total
    })

def books(request):
    # Get all categories
    categories = Category.objects.all()

    # Get query parameters
    search_query = request.GET.get('q', '')
    category_id = request.GET.get('category', '')
    sort_by = request.GET.get('sort', '')
    sale_filter = request.GET.get('sale', '')

    # Start with all books
    books = Book.objects.all()

    # Filter by search
    if search_query:
        books = books.filter(title__icontains=search_query)

    # Filter by category
    if category_id:
        books = books.filter(category_id=category_id)

    # Handle special filters
    if sale_filter == 'true':
        books = books.filter(original_price__isnull=False).filter(original_price__gt=models.F('price'))

    # Handle sorting
    if sort_by == 'title':
        books = books.order_by('title')
    elif sort_by == 'price_low':
        books = books.order_by('price')
    elif sort_by == 'price_high':
        books = books.order_by('-price')
    elif sort_by == 'newest':
        books = books.order_by('-created_at')
    elif sort_by == 'best_sellers':
        books = books.filter(is_bestseller=True)
    elif sort_by == 'editors_picks':
        books = books.filter(is_bestseller=True)[:8]
    elif sort_by == 'new':
        books = books.filter(is_new_release=True)
    elif sort_by == 'popular':
        books = books.order_by('-created_at')
    else:
        books = books.order_by('-created_at')  # Default sort

    # Get section data (before applying filters)
    best_sellers = Book.objects.filter(is_bestseller=True)
    new_arrivals = Book.objects.filter(is_new_release=True)
    on_sale_books = Book.objects.filter(original_price__isnull=False).filter(original_price__gt=models.F('price'))
    editor_picks = Book.objects.filter(is_bestseller=True)[:8]  # Use bestsellers as editor's picks for now
    
    # Get recently viewed books from session (if you implement this)
    recently_viewed_ids = request.session.get('recently_viewed', [])
    recently_viewed = Book.objects.filter(id__in=recently_viewed_ids) if recently_viewed_ids else []
    
    # For recommended books, you could implement user-based recommendations
    # For now, use some popular books
    recommended_books = Book.objects.all()[:8]

    context = {
        'books': books,
        'categories': categories,
        'selected_category': category_id,
        'search_query': search_query,
        'best_sellers': best_sellers,
        'new_arrivals': new_arrivals,
        'on_sale_books': on_sale_books,
        'editor_picks': editor_picks,
        'recently_viewed': recently_viewed,
        'recommended_books': recommended_books,
    }

    return render(request, 'shop/books.html', context)


# Authentication Views
def signup_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            
            # Check if this is an AJAX request
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True})
            else:
                messages.success(request, 'Account created successfully!')
                return redirect('shop:home')
        else:
            # Check if this is an AJAX request
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': 'Invalid form data. Please check your inputs.'})
    else:
        form = UserCreationForm()
    
    # For non-AJAX GET requests, render the full page
    if request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return render(request, 'shop/signup.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {username}!')
                return redirect('shop:home')
            else:
                messages.error(request, 'Invalid username or password.')
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = AuthenticationForm()
    return render(request, 'shop/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('shop:home')

# Search results page - simple list without animations
def search_results(request):
    # Get query parameters
    search_query = request.GET.get('q', '')
    category_id = request.GET.get('category', '')
    sort_by = request.GET.get('sort', '')
    page = request.GET.get('page', 1)
    
    # Start with all books
    books = Book.objects.all()
    
    # Filter by search
    if search_query:
        books = books.filter(title__icontains=search_query)
    
    # Filter by category
    if category_id:
        books = books.filter(category_id=category_id)
    
    # Handle sorting
    if sort_by == 'title':
        books = books.order_by('title')
    elif sort_by == 'price_low':
        books = books.order_by('price')
    elif sort_by == 'price_high':
        books = books.order_by('-price')
    elif sort_by == 'newest':
        books = books.order_by('-created_at')
    else:
        books = books.order_by('-created_at')  # Default sort
    
    # Pagination - 12 books per page
    paginator = Paginator(books, 12)
    books_page = paginator.get_page(page)
    
    # Get all categories for filter dropdown
    categories = Category.objects.all()
    
    context = {
        'books': books_page,
        'categories': categories,
        'search_query': search_query,
        'selected_category': category_id,
        'sort_by': sort_by,
    }
    
    return render(request, 'shop/search_results.html', context)

# Wishlist views
@login_required
def wishlist_view(request):
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('book')
    return render(request, 'shop/wishlist.html', {'wishlist_items': wishlist_items})

@login_required
def add_to_wishlist(request, book_id):
    if request.method == 'POST':
        try:
            book = get_object_or_404(Book, id=book_id)
            wishlist_item, created = Wishlist.objects.get_or_create(
                user=request.user,
                book=book
            )
            
            if created:
                message = f'{book.title} added to wishlist!'
                success = True
            else:
                message = f'{book.title} is already in your wishlist!'
                success = False
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': success,
                    'message': message
                })
            
            if success:
                messages.success(request, message)
            else:
                messages.info(request, message)
                
        except Exception as e:
            message = 'Error adding to wishlist'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': message
                })
            messages.error(request, message)
    
    return redirect('shop:wishlist')

@login_required
def remove_from_wishlist(request, book_id):
    if request.method == 'POST':
        try:
            book = get_object_or_404(Book, id=book_id)
            wishlist_item = Wishlist.objects.filter(user=request.user, book=book).first()
            
            if wishlist_item:
                wishlist_item.delete()
                message = f'{book.title} removed from wishlist!'
                success = True
            else:
                message = 'Item not found in wishlist!'
                success = False
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': success,
                    'message': message
                })
            
            if success:
                messages.success(request, message)
            else:
                messages.error(request, message)
                
        except Exception as e:
            message = 'Error removing from wishlist'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': message
                })
            messages.error(request, message)
    
    return redirect('shop:wishlist')

@login_required
def move_to_cart_from_wishlist(request, book_id):
    if request.method == 'POST':
        try:
            book = get_object_or_404(Book, id=book_id)
            
            # Remove from wishlist
            wishlist_item = Wishlist.objects.filter(user=request.user, book=book).first()
            if wishlist_item:
                wishlist_item.delete()
            
            # Add to cart
            cart = request.session.get('cart', {})
            book_id_str = str(book.id)
            
            if book_id_str in cart:
                cart[book_id_str] += 1
            else:
                cart[book_id_str] = 1
            
            request.session['cart'] = cart
            
            message = f'{book.title} moved to cart!'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'message': message,
                    'cart_count': sum(cart.values())
                })
            
            messages.success(request, message)
            
        except Exception as e:
            message = 'Error moving item to cart'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': message
                })
            messages.error(request, message)
    
    return redirect('shop:wishlist')

# About Us page
def about(request):
    return render(request, 'shop/about.html')

# Contact page
def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name', '')
        email = request.POST.get('email', '')
        subject = request.POST.get('subject', '')
        message = request.POST.get('message', '')
        messages.success(request, 'Your message has been sent successfully!')
        return redirect('shop:contact')
        try:
            # Send email
            send_mail(
                subject=f'Contact Form: {subject}',
                message=f'Name: {name}\nEmail: {email}\n\nMessage:\n{message}',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.DEFAULT_FROM_EMAIL],
                fail_silently=False,
            )
            messages.success(request, 'Your message has been sent successfully! We will get back to you soon.')
            return redirect('shop:contact')
        except Exception as e:
            messages.error(request, 'There was an error sending your message. Please try again.')
            return render(request, 'shop/contact.html')
    
    return render(request, 'shop/contact.html')

# My Orders view
@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'shop/my_orders.html', {'orders': orders})

# Order Details view
@login_required
def order_details(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    order_items = OrderItem.objects.filter(order=order).select_related('book')
    
    # Calculate totals
    subtotal = sum(item.book.price * item.quantity for item in order_items)
    shipping = decimal.Decimal('50.00')
    grand_total = subtotal + shipping
    
    return render(request, 'shop/order_details.html', {
        'order': order,
        'order_items': order_items,
        'subtotal': subtotal,
        'shipping': shipping,
        'grand_total': grand_total
    })