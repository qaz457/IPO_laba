from django.urls import path, include
from . import views
from rest_framework.routers import DefaultRouter
from django.contrib.auth import views as auth_views
from rest_framework.authtoken.views import obtain_auth_token

router = DefaultRouter()
router.register(r'products', views.ProductViewSet, basename='products')
router.register(r'categories', views.ProductCategoryViewSet, basename='categories')
router.register(r'manufacturers', views.ManufacturerViewSet, basename='manufacturers')
router.register(r'carts', views.CartViewSet, basename='carts')
router.register(r'cart-items', views.CartItemViewSet, basename='cart-items')

urlpatterns = [
    # Основные страницы
    path('', views.base, name='base'),
    path('about/', views.author, name='author'),
    path('store/', views.shop, name='shop'),
    path('catalog/', views.product_list, name='catalog'),
    path('catalog/<int:pk>/', views.item, name='item'),
    path('dynamic-catalog/', views.dynamic_catalog, name='dynamic_catalog'),

    # Корзина
    path('cart/add/<int:item_id>/', views.cart_add, name='cart_add'),
    path('cart/update/<int:item_id>/', views.cart_update, name='cart_update'),
    path('cart/remove/<int:item_id>/', views.cart_remove, name='cart_remove'),
    path('cart/', views.cart_view, name='cart_view'),

    # Оформление заказа
    path('checkout/', views.checkout, name='checkout'),

    # Аутентификация
    path('register/', views.register, name='register'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Личный кабинет
    path('profile/', views.profile, name='profile'),
    path('my-orders/', views.my_orders, name='my_orders'),
    path('password-change/', auth_views.PasswordChangeView.as_view(
        template_name='password_change.html',
        success_url='/profile/'
    ), name='password_change'),

    # API
    path('api/', include(router.urls)),
    path('api/token/', obtain_auth_token, name='api_token_auth'),
    path('api/me/', views.api_me, name='api_me'),               # ← добавлен
    path('api/orders/', views.api_orders, name='api_orders'),   # ← добавлен
    path('api/cart/add/', views.api_cart_add, name='api_cart_add'),
    path('api/cart/count/', views.api_cart_count, name='api_cart_count'),
    path('api/products-list/', views.api_products_list, name='api_products_list'),

    # Debug (только для staff)
    path('debug/', views.debug_products, name='debug'),
]