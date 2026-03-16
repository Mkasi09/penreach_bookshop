from django.contrib import admin
from .models import Book, Category, Review, Order, OrderItem


class ReviewInline(admin.TabularInline):
    model = Review
    extra = 0
    readonly_fields = ['user', 'rating', 'comment', 'created_at']
    can_delete = False
    max_num = 10


class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'book_count')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}

    def book_count(self, obj):
        return obj.books.count()
    book_count.short_description = 'Number of Books'


class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'category', 'price', 'stock_quantity', 'is_bestseller', 'is_new_release', 'created_at')
    list_filter = ('category', 'is_bestseller', 'is_new_release', 'format', 'language', 'publication_year')
    search_fields = ('title', 'author', 'publisher', 'isbn')
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('price', 'stock_quantity', 'is_bestseller', 'is_new_release')
    ordering = ('-created_at',)
    list_per_page = 25

    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'author', 'category', 'description', 'image')
        }),
        ('Publishing Details', {
            'fields': ('publisher', 'publication_year', 'isbn', 'language', 'format'),
            'classes': ('wide',)
        }),
        ('Physical Specifications', {
            'fields': ('pages', 'dimensions', 'weight'),
            'classes': ('wide',)
        }),
        ('Content', {
            'fields': ('table_of_contents',),
            'classes': ('wide',)
        }),
        ('Pricing & Inventory', {
            'fields': ('price', 'original_price', 'stock_quantity', 'is_bestseller', 'is_new_release'),
            'classes': ('wide',)
        }),
        ('Marketing & Related', {
            'fields': ('related_books',),
            'classes': ('wide',)
        }),
        ('System Information', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    inlines = [ReviewInline]

    actions = ['mark_as_bestseller', 'mark_as_new_release']

    def mark_as_bestseller(self, request, queryset):
        updated = queryset.update(is_bestseller=True)
        self.message_user(request, f'{updated} books were successfully marked as bestsellers.')

    def mark_as_new_release(self, request, queryset):
        updated = queryset.update(is_new_release=True)
        self.message_user(request, f'{updated} books were successfully marked as new releases.')

    def save_model(self, request, obj, form, change):
        if obj.original_price and obj.original_price < obj.price:
            obj.original_price = None
        super().save_model(request, obj, form, change)


class ReviewAdmin(admin.ModelAdmin):
    list_display = ('book', 'user', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('book__title', 'user__username', 'comment')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('book', 'quantity')


class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'full_name', 'total_amount', 'created_at', 'paid')
    list_filter = ('paid', 'created_at')
    search_fields = ('full_name', 'email', 'phone')
    readonly_fields = ('total_amount', 'created_at')
    ordering = ('-created_at',)
    inlines = [OrderItemInline]

    fieldsets = (
        ('Customer Information', {
            'fields': ('user', 'full_name', 'email', 'phone', 'address')
        }),
        ('Order Details', {
            'fields': ('total_amount', 'paid'),
            'classes': ('collapse',)
        }),
        ('System Information', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'book', 'quantity')
    list_filter = ('order', 'book')
    search_fields = ('order__id', 'book__title')
    ordering = ('-order__created_at',)


admin.site.register(Category, CategoryAdmin)
admin.site.register(Book, BookAdmin)
admin.site.register(Review, ReviewAdmin)
admin.site.register(Order, OrderAdmin)
admin.site.register(OrderItem, OrderItemAdmin)

admin.site.site_header = "Penreach Bookshop Administration"
admin.site.site_title = "Penreach Bookshop Admin"
admin.site.index_title = "Welcome to Penreach Bookshop Admin"