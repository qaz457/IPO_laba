import logging
from io import BytesIO

from django.conf import settings
from django.core.mail import EmailMessage
from openpyxl import Workbook

logger = logging.getLogger(__name__)


def build_order_excel(order, items, total_price):
    """Собирает Excel-чек по заказу и возвращает его как BytesIO."""
    wb = Workbook()
    ws = wb.active
    ws.title = f"Заказ №{order.id}"
    ws.append(["Товар", "Количество", "Цена за ед.", "Сумма"])

    for it in items:
        ws.append([
            it.product.name,
            it.quantity,
            float(it.product.price),
            float(it.item_price()),
        ])

    ws.append(["", "", "Итого:", float(total_price)])

    excel_file = BytesIO()
    wb.save(excel_file)
    excel_file.seek(0)
    return excel_file


def send_order_confirmation_email(user, order, items, total_price, address, phone):
    """Отправляет письмо с подтверждением заказа и прикладывает Excel-чек."""
    if not user.email:
        return

    excel_file = build_order_excel(order, items, total_price)

    try:
        items_list = '\n'.join([
            f"  • {it.product.name} × {it.quantity} шт. = {it.item_price()} руб."
            for it in items
        ])
        body = (
            f"Здравствуйте, {user.first_name or user.username}!\n\n"
            f"Ваш заказ №{order.id} успешно оформлен.\n\n"
            f"Состав заказа:\n{items_list}\n\n"
            f"Итого: {total_price} руб.\n\n"
            f"Адрес доставки: {address}\n"
            f"Телефон: {phone}\n\n"
            f"Во вложении — чек в формате Excel.\n\n"
            f"Спасибо за покупку!\nМагазин «Знаем Играем»"
        )
        email = EmailMessage(
            subject=f"Чек заказа №{order.id} — Знаем Играем",
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email],
        )
        email.attach(
            f"check_{order.id}.xlsx",
            excel_file.getvalue(),
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        email.send(fail_silently=False)
    except Exception:
        logger.exception("Не удалось отправить письмо с чеком для заказа №%s", order.id)
