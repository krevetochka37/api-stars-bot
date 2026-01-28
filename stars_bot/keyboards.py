"""
Клавиатуры для Stars Payment Bot
"""
from aiogram.utils.keyboard import InlineKeyboardBuilder

from stars_bot.ui.translations import tr


def build_payment_inline_keyboard(invoice_link: str, lang: str) -> InlineKeyboardBuilder:
    """Создает inline клавиатуру с кнопкой оплаты"""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr(lang, "btn_pay"), url=invoice_link)
    builder.adjust(1)
    return builder

