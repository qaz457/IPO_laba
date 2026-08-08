from rest_framework import serializers
from .models import Product, ProductCategory, Manufacturer, Cart, CartItem, Profile, Order, OrderItem


class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = '__all__'


class ManufacturerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Manufacturer
        fields = '__all__'


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = '__all__'


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        source='product',
        write_only=True
    )
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ['id', 'cart', 'product', 'product_id', 'quantity', 'total_price']
        read_only_fields = ['cart']

    def get_total_price(self, obj):
        return obj.item_price()


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ['id', 'user', 'date_creation', 'items', 'total_price']
        read_only_fields = ['user', 'date_creation']

    def get_total_price(self, obj):
        return obj.total_price()



class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    favorite_category_name = serializers.CharField(
        source='favorite_category.name', read_only=True, default=None
    )

    class Meta:
        model = Profile
        fields = [
            'username', 'email',
            'full_name', 'phone', 'address',
            'city', 'favorite_category', 'favorite_category_name',
            'role', 'role_display',
        ]

        read_only_fields = ['role', 'role_display']


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'product_name', 'quantity', 'price', 'total']

    def get_total(self, obj):
        return obj.item_price()


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'username', 'date_creation',
            'address', 'phone', 'comment',
            'total_price', 'items',
        ]
        read_only_fields = ['date_creation', 'total_price', 'username']