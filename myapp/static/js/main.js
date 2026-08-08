// static/js/main.js

// Получение CSRF токена
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

const csrftoken = getCookie('csrftoken');

// Показать уведомление
function showNotification(message, type = 'success') {
    const alertHtml = `
        <div class="alert alert-${type} alert-dismissible fade show position-fixed top-0 end-0 m-3" style="z-index: 9999; min-width: 300px;" role="alert">
            <i class="bi ${type === 'success' ? 'bi-check-circle' : 'bi-exclamation-triangle'}"></i>
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        </div>
    `;
    document.body.insertAdjacentHTML('beforeend', alertHtml);
    setTimeout(() => {
        const alertDiv = document.querySelector('.alert');
        if (alertDiv) alertDiv.remove();
    }, 3000);
}

// Показать спиннер загрузки
function showSpinner(containerId) {
    const container = document.getElementById(containerId);
    if (container) {
        const spinner = `
            <div class="text-center py-5">
                <div class="spinner-border text-primary" role="status">
                    <span class="visually-hidden">Загрузка...</span>
                </div>
                <p class="mt-3 text-muted">Загрузка товаров...</p>
            </div>
        `;
        container.innerHTML = spinner;
    }
}

// Функция загрузки товаров из API
async function loadProductsFromAPI(filters = {}) {
    const container = document.getElementById('api-products-container');
    if (!container) return;

    showSpinner('api-products-container');

    let url = '/api/products/';
    const params = new URLSearchParams();

    if (filters.category) params.append('category', filters.category);
    if (filters.search) params.append('search', filters.search);
    if (params.toString()) url += '?' + params.toString();

    try {
        const response = await fetch(url, {
            headers: {
                'Accept': 'application/json',
            }
        });

        if (!response.ok) throw new Error('Ошибка загрузки данных');

        const products = await response.json();
        renderProductsDynamic(products);

    } catch (error) {
        console.error('API Error:', error);
        container.innerHTML = `
            <div class="text-center py-5">
                <i class="bi bi-exclamation-triangle display-1 text-danger"></i>
                <h3 class="mt-3">Ошибка загрузки</h3>
                <p class="text-muted">Не удалось загрузить товары. Попробуйте позже.</p>
                <button class="btn btn-primary" onclick="location.reload()">Обновить</button>
            </div>
        `;
    }
}

// Динамический рендеринг товаров
function renderProductsDynamic(products) {
    const container = document.getElementById('api-products-container');
    if (!container) return;

    if (!products || products.length === 0) {
        container.innerHTML = `
            <div class="text-center py-5">
                <i class="bi bi-emoji-frown display-1 text-muted"></i>
                <h3 class="mt-3">Товары не найдены</h3>
            </div>
        `;
        return;
    }

    let html = '<div class="row g-4">';

    products.forEach(product => {
        // Получаем URL изображения
        let imageUrl = '/static/images/placeholder.jpg';
        if (product.image) {
            imageUrl = product.image;
        }

        html += `
            <div class="col-md-4 col-lg-3">
                <div class="card h-100 shadow-sm">
                    <img src="${imageUrl}" class="card-img-top" alt="${product.name}" style="height: 200px; object-fit: cover;">
                    <div class="card-body">
                        <h5 class="card-title">${escapeHtml(product.name)}</h5>
                        <p class="card-text text-muted small">${escapeHtml(product.description?.substring(0, 100) || '')}...</p>
                        <div class="d-flex justify-content-between align-items-center">
                            <span class="h5 text-primary mb-0">${product.price} руб.</span>
                            <span class="badge bg-secondary">В наличии: ${product.stock}</span>
                        </div>
                    </div>
                    <div class="card-footer bg-white border-top-0">
                        <div class="d-grid gap-2">
                            <button class="btn btn-primary add-to-cart-api" data-product-id="${product.id}">
                                <i class="bi bi-cart-plus"></i> В корзину
                            </button>
                            <a href="/catalog/${product.id}/" class="btn btn-outline-secondary">Подробнее</a>
                        </div>
                    </div>
                </div>
            </div>
        `;
    });

    html += '</div>';
    container.innerHTML = html;

    // Привязываем обработчики к новым кнопкам
    attachCartHandlers();
}

// Функция добавления в корзину через API
async function addToCartAPI(productId, quantity = 1) {
    try {
        const response = await fetch('/api/cart/add/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrftoken,
            },
            body: JSON.stringify({
                product_id: productId,
                quantity: quantity
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.message || 'Ошибка добавления');
        }

        const data = await response.json();
        showNotification(data.message || 'Товар добавлен в корзину!', 'success');
        updateCartCount();
        return true;

    } catch (error) {
        console.error('Cart API Error:', error);
        showNotification(error.message || 'Ошибка при добавлении товара', 'danger');
        return false;
    }
}

// Привязка обработчиков к кнопкам корзины
function attachCartHandlers() {
    document.querySelectorAll('.add-to-cart-api, .add-to-cart').forEach(button => {
        // Убираем старые обработчики, чтобы не дублировать
        button.removeEventListener('click', handleCartClick);
        button.addEventListener('click', handleCartClick);
    });
}

// Обработчик клика по кнопке корзины
async function handleCartClick(event) {
    const button = event.currentTarget;
    const productId = button.dataset.productId;

    // Получаем количество, если есть поле ввода
    const quantityInput = document.querySelector(`#quantity-${productId}`);
    const quantity = quantityInput ? parseInt(quantityInput.value) : 1;

    // Добавляем анимацию
    button.disabled = true;
    button.innerHTML = '<span class="spinner-border spinner-border-sm" role="status"></span> Добавление...';

    await addToCartAPI(productId, quantity);

    button.disabled = false;
    button.innerHTML = '<i class="bi bi-cart-plus"></i> В корзину';
}

// Обновление счетчика корзины
async function updateCartCount() {
    try {
        const response = await fetch('/api/cart/count/');
        if (response.ok) {
            const data = await response.json();
            let cartBadge = document.querySelector('.cart-badge');

            if (!cartBadge) {
                const cartLink = document.querySelector('a[href="{% url "cart_view" %}"]');
                if (cartLink) {
                    cartLink.innerHTML += '<span class="cart-badge badge bg-danger ms-1" style="display: none;">0</span>';
                    cartBadge = document.querySelector('.cart-badge');
                }
            }

            if (cartBadge && data.count > 0) {
                cartBadge.textContent = data.count;
                cartBadge.style.display = 'inline';
            } else if (cartBadge) {
                cartBadge.style.display = 'none';
            }
        }
    } catch (error) {
        console.error('Error updating cart count:', error);
    }
}

// Escape HTML для безопасности
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Загрузка категорий для фильтра
async function loadCategoriesFilter() {
    try {
        const response = await fetch('/api/categories/');
        if (response.ok) {
            const categories = await response.json();
            const filterSelect = document.getElementById('category-filter');
            if (filterSelect) {
                filterSelect.innerHTML = '<option value="">Все категории</option>';
                categories.forEach(cat => {
                    filterSelect.innerHTML += `<option value="${cat.id}">${escapeHtml(cat.name)}</option>`;
                });
            }
        }
    } catch (error) {
        console.error('Error loading categories:', error);
    }
}

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    // Проверяем, есть ли контейнер для API товаров
    if (document.getElementById('api-products-container')) {
        loadProductsFromAPI();

        // Привязываем обработчик формы фильтрации
        const filterForm = document.getElementById('api-filter-form');
        if (filterForm) {
            filterForm.addEventListener('submit', async function(e) {
                e.preventDefault();
                const category = document.getElementById('category-filter')?.value || '';
                const search = document.getElementById('search-input')?.value || '';
                await loadProductsFromAPI({ category, search });
            });
        }
    }

    // Инициализируем счетчик корзины
    updateCartCount();

    // Привязываем существующие кнопки
    attachCartHandlers();
});