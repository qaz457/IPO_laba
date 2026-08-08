import logging

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from rest_framework import viewsets, permissions, status
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError

from .forms import CustomUserCreationForm
from .models import Product, ProductCategory, Manufacturer, Cart, CartItem, Order, OrderItem, Profile
from .serializers import (
    ProductSerializer, ProductCategorySerializer,
    ManufacturerSerializer, CartSerializer, CartItemSerializer,
    ProfileSerializer, OrderSerializer,
)
from .utils import send_order_confirmation_email

logger = logging.getLogger(__name__)


class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_authenticated and request.user.is_staff

def base(request):
    popular_products = Product.objects.all().order_by('-id')[:6]
    categories = ProductCategory.objects.all()
    return render(request, 'shop/index.html', {
        'popular_products': popular_products,
        'categories': categories,
    })


def author(request):
    return render(request, 'author.html')


def shop(request):
    return render(request, 'shop.html')


def dynamic_catalog(request):
    return render(request, 'shop/dynamic_catalog.html')


@login_required
def debug_products(request):
    if not request.user.is_staff:
        return redirect('base')
    products = Product.objects.all().values('id', 'name')
    return render(request, 'debug_products.html', {'products': products})



def product_list(request):
    products = Product.objects.all()
    categories = ProductCategory.objects.all()
    manufacturers = Manufacturer.objects.all()

    category_id = request.GET.get('category')
    if category_id:
        products = products.filter(category_id=category_id)

    manufacturer_id = request.GET.get('manufacturer')
    if manufacturer_id:
        products = products.filter(manufacturer_id=manufacturer_id)

    search_query = request.GET.get('search')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) | Q(description__icontains=search_query)
        )

    paginator = Paginator(products, 9)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'shop/catalog.html', {
        'products': page_obj,
        'categories': categories,
        'manufacturers': manufacturers,
        'selected_category': category_id,
        'selected_manufacturer': manufacturer_id,
        'search_query': search_query,
    })


def item(request, pk):
    product = get_object_or_404(Product, pk=pk)
    related_products = Product.objects.filter(category=product.category).exclude(id=product.id)[:4]
    return render(request, 'shop/product_detail.html', {
        'product': product,
        'related_products': related_products,
        'item_pk': pk,
    })


@login_required
def cart_add(request, item_id):
    if request.method != 'POST':
        return redirect('cart_view')

    product = get_object_or_404(Product, pk=item_id)
    cart, _ = Cart.objects.get_or_create(user=request.user)
    quantity = max(1, int(request.POST.get('quantity', 1)))

    current_in_cart = 0
    existing = CartItem.objects.filter(cart=cart, product=product).first()
    if existing:
        current_in_cart = existing.quantity

    if current_in_cart + quantity > product.stock:
        available = product.stock - current_in_cart
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'message': f'Доступно только {product.stock} шт.',
            }, status=400)
        messages.error(request, f'Доступно только {available} шт. для добавления.')
        return redirect('cart_view')

    cart_item, created = CartItem.objects.get_or_create(
        cart=cart, product=product,
        defaults={'quantity': quantity}
    )
    if not created:
        cart_item.quantity += quantity
        cart_item.save()

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'message': f'{product.name} добавлен в корзину',
            'cart_count': cart.items.count(),
        })
    messages.success(request, f'{product.name} добавлен в корзину.')
    return redirect('cart_view')


@login_required
def cart_update(request, item_id):
    if request.method == 'POST':
        quantity = int(request.POST.get('quantity', 1))
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart_item = get_object_or_404(CartItem, cart=cart, product_id=item_id)

        if quantity > cart_item.product.stock:
            quantity = cart_item.product.stock
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': f"Максимальное количество — {cart_item.product.stock}",
                }, status=400)
            messages.error(request, f"Максимальное количество — {cart_item.product.stock}")

        cart_item.quantity = quantity
        cart_item.save()
        total_price = sum(i.item_price() for i in CartItem.objects.filter(cart=cart))

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'message': 'Количество обновлено',
                'item_total': cart_item.item_price(),
                'total_price': total_price,
            })
        messages.success(request, f"Количество обновлено до {cart_item.quantity}")
    return redirect('cart_view')


@login_required
def cart_remove(request, item_id):
    cart = get_object_or_404(Cart, user=request.user)
    cart_item = get_object_or_404(CartItem, cart=cart, product_id=item_id)
    product_name = cart_item.product.name
    cart_item.delete()
    messages.success(request, f"{product_name} удалён из корзины")
    return redirect('cart_view')


@login_required
def cart_view(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    items = CartItem.objects.filter(cart=cart).select_related('product')
    for it in items:
        it.total = it.product.price * it.quantity
    total_price = sum(it.total for it in items)
    return render(request, 'cart.html', {'cart_items': items, 'total_price': total_price})



@login_required
def checkout(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    items = CartItem.objects.filter(cart=cart).select_related('product')

    if not items.exists():
        messages.error(request, 'Ваша корзина пуста.')
        return redirect('cart_view')

    if request.method == 'POST':
        address = request.POST.get('address', '').strip()
        phone = request.POST.get('phone', '').strip()
        comment = request.POST.get('comment', '').strip()

        if not address or not phone:
            messages.error(request, "Заполните все обязательные поля")
            return render(request, 'checkout.html', {
                'items': items,
                'total_price': sum(i.item_price() for i in items),
            })

        total_price = sum(i.item_price() for i in items)
        order = Order.objects.create(
            user=request.user,
            address=address,
            phone=phone,
            comment=comment,
            total_price=total_price,
        )

        for it in items:
            OrderItem.objects.create(
                order=order,
                product=it.product,
                quantity=it.quantity,
                price=it.product.price,
            )
            it.product.stock = max(0, it.product.stock - it.quantity)
            it.product.save()

        send_order_confirmation_email(
            user=request.user,
            order=order,
            items=items,
            total_price=total_price,
            address=address,
            phone=phone,
        )

        items.delete()
        messages.success(request, f"Заказ №{order.id} успешно оформлен!")
        return redirect('my_orders')

    return render(request, 'checkout.html', {
        'items': items,
        'total_price': sum(i.item_price() for i in items),
    })


def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('base')
    else:
        form = CustomUserCreationForm()
    return render(request, 'registration/register.html', {'form': form})


@login_required
def profile(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        user = request.user


        new_email = request.POST.get('email', user.email).strip()
        try:
            validate_email(new_email)
            user.email = new_email
        except DjangoValidationError:
            messages.error(request, '❌ Введите корректный email-адрес.')
            return redirect('profile')

        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.save()

        profile_obj.full_name = request.POST.get('full_name', '')
        profile_obj.phone = request.POST.get('phone', '')
        profile_obj.address = request.POST.get('address', '')
        profile_obj.city = request.POST.get('city', '')
        fav_cat_id = request.POST.get('favorite_category')
        profile_obj.favorite_category_id = fav_cat_id if fav_cat_id else None
        profile_obj.save()

        messages.success(request, '✅ Профиль успешно обновлён!')
        return redirect('profile')

    orders = Order.objects.filter(user=request.user)
    categories = ProductCategory.objects.all()

    return render(request, 'profile.html', {
        'profile': profile_obj,
        'orders_count': orders.count(),
        'total_spent': orders.aggregate(total=models.Sum('total_price'))['total'] or 0,
        'categories': categories,
    })


@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).order_by('-date_creation')
    return render(request, 'my_orders.html', {'orders': orders})



class ProductCategoryViewSet(viewsets.ModelViewSet):
    queryset = ProductCategory.objects.all()
    serializer_class = ProductCategorySerializer
    authentication_classes = [TokenAuthentication, SessionAuthentication]
    permission_classes = [IsAdminOrReadOnly]


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    authentication_classes = [TokenAuthentication, SessionAuthentication]
    permission_classes = [IsAdminOrReadOnly]


class ManufacturerViewSet(viewsets.ModelViewSet):
    queryset = Manufacturer.objects.all()
    serializer_class = ManufacturerSerializer
    authentication_classes = [TokenAuthentication, SessionAuthentication]
    permission_classes = [IsAdminOrReadOnly]


class CartViewSet(viewsets.ModelViewSet):
    serializer_class = CartSerializer
    authentication_classes = [TokenAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CartItemViewSet(viewsets.ModelViewSet):
    serializer_class = CartItemSerializer
    authentication_classes = [TokenAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return CartItem.objects.filter(cart__user=self.request.user)

    def perform_create(self, serializer):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        serializer.save(cart=cart)



@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def api_me(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == 'GET':
        return Response(ProfileSerializer(profile_obj).data)

    serializer = ProfileSerializer(profile_obj, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_orders(request):

    if request.user.is_staff:
        orders = Order.objects.all().order_by('-date_creation')
    else:
        orders = Order.objects.filter(user=request.user).order_by('-date_creation')

    return Response(OrderSerializer(orders, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_cart_add(request):
    product_id = request.data.get('product_id')
    quantity = int(request.data.get('quantity', 1))

    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': 'Товар не найден'}, status=404)

    cart, _ = Cart.objects.get_or_create(user=request.user)

    existing = CartItem.objects.filter(cart=cart, product=product).first()
    current_in_cart = existing.quantity if existing else 0
    if current_in_cart + quantity > product.stock:
        return Response(
            {'error': f'Недостаточно товара на складе. Доступно: {product.stock} шт.'},
            status=400
        )

    cart_item, created = CartItem.objects.get_or_create(
        cart=cart, product=product,
        defaults={'quantity': quantity}
    )
    if not created:
        cart_item.quantity += quantity
        cart_item.save()

    cart_count = cart.items.aggregate(total=models.Sum('quantity'))['total'] or 0
    return Response({
        'success': True,
        'message': f'{product.name} добавлен в корзину',
        'cart_count': cart_count,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_cart_count(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    count = cart.items.aggregate(total=models.Sum('quantity'))['total'] or 0
    return Response({'count': count})


@api_view(['GET'])
def api_products_list(request):

    products = Product.objects.all()

    category_id = request.GET.get('category')
    if category_id:
        products = products.filter(category_id=category_id)

    search = request.GET.get('search')
    if search:
        products = products.filter(
            Q(name__icontains=search) | Q(description__icontains=search)
        )


    page_size = min(int(request.GET.get('page_size', 20)), 100)
    paginator = Paginator(products, page_size)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    data = [{
        'id': p.id,
        'name': p.name,
        'description': p.description,
        'price': str(p.price),
        'stock': p.stock,
        'image': f"/static/{p.image}" if p.image else None,
        'category': p.category.name,
        'manufacturer': p.manufacturer.name,
    } for p in page_obj]

    return Response({
        'count': paginator.count,
        'num_pages': paginator.num_pages,
        'current_page': page_obj.number,
        'results': data,
    })