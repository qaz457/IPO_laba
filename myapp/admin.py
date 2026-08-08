from django.contrib import admin
from .models import Product, ProductCategory, CartItem, Cart, Manufacturer, Order, OrderItem


class CartItemInLine(admin.TabularInline):
    model = CartItem
    extra = 1


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("user", "date_creation")
    inlines = [CartItemInLine]


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "stock", "category", "manufacturer")
    list_filter = ("category", "manufacturer")
    search_fields = ("name",)


@admin.register(Manufacturer)
class ManufacturerAdmin(admin.ModelAdmin):
    list_display = ("name", "country")
    search_fields = ("name",)


admin.site.register(CartItem)
admin.site.register(Order)
admin.site.register(OrderItem)
