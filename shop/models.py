from django.db import models
from django.contrib.auth.models import User

class Category(models.Model):
    name = models.CharField(max_length=100)
    # Add slug for better URLs if you want
    slug = models.SlugField(unique=True, null=True, blank=True)
    
    class Meta:
        verbose_name_plural = "Categories"
    
    def __str__(self):
        return self.name
    
    def get_absolute_url(self):
        return reverse('category_books', args=[self.slug])


class Book(models.Model):
    # Format choices
    FORMAT_CHOICES = [
        ('hardcover', 'Hardcover'),
        ('paperback', 'Paperback'),
        ('ebook', 'eBook'),
        ('audiobook', 'Audiobook'),
    ]
    
    # Basic fields (your existing ones)
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='books')
    image = models.ImageField(upload_to='books/', blank=True, null=True)
    
    # New fields for more information
    publisher = models.CharField(max_length=200, blank=True)
    publication_year = models.IntegerField(null=True, blank=True)
    isbn = models.CharField(max_length=13, blank=True, help_text="13-digit ISBN")
    pages = models.IntegerField(null=True, blank=True)
    language = models.CharField(max_length=50, default="English")
    format = models.CharField(max_length=50, choices=FORMAT_CHOICES, default='paperback')
    dimensions = models.CharField(max_length=100, blank=True, help_text="e.g., 6 x 9 inches")
    weight = models.CharField(max_length=50, blank=True, help_text="e.g., 1.2 lbs")
    table_of_contents = models.TextField(blank=True)
    
    # Inventory and marketing fields
    stock_quantity = models.IntegerField(default=0)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_bestseller = models.BooleanField(default=False)
    is_new_release = models.BooleanField(default=False)
    
    # For similar books functionality
    related_books = models.ManyToManyField('self', blank=True, symmetrical=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        pass
        
    
    def __str__(self):
        return self.title
    
    def get_absolute_url(self):
        return reverse('book_detail', args=[str(self.id)])
    
    @property
    def discount_percentage(self):
        """Calculate discount percentage if on sale"""
        if self.original_price and self.original_price > self.price:
            discount = ((self.original_price - self.price) / self.original_price) * 100
            return round(discount)
        return 0
    
    @property
    def is_in_stock(self):
        """Check if book is in stock"""
        return self.stock_quantity > 0
    
    @property
    def is_out_of_stock(self):
        return self.stock_quantity == 0
    
    @property
    def is_low_stock(self):
        return 0 < self.stock_quantity <= 10


# Add Review model for the reviews section
class Review(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])  # 1-5 stars
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        pass
        
        unique_together = ['book', 'user']  # One review per user per book
    
    def __str__(self):
        return f"{self.user.username}'s review of {self.book.title}"


class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=15)
    address = models.TextField()
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    paid = models.BooleanField(default=False)

    def __str__(self):
        return f"Order {self.id}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()

    def __str__(self):
        return self.book.title


class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'book']  # One wishlist item per user per book
        
    def __str__(self):
        return f"{self.user.username}'s wishlist: {self.book.title}"
