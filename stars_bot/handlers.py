"""
Обработчики для Stars Payment Bot
"""
import logging

from aiogram import Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import Message, PreCheckoutQuery, CallbackQuery

from stars_bot.notifications import send_stars_payment_callback
from stars_bot.ui.translations import tr
from stars_bot.utils import get_stars_amount_for_credits

from . import services, transport
from .keyboards import build_payment_inline_keyboard

logger = logging.getLogger(__name__)

dp = Dispatcher()


def _extract_payment_id_from_payload(payload: str) -> int | None:
    """Извлекает payment_id из payload. Возвращает None если payload невалидный."""
    if not payload or not payload.startswith("payment_"):
        return None
    try:
        return int(payload.split("_", 1)[1])
    except (ValueError, IndexError):
        return None


@dp.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery) -> None:
    """Обработчик предпродажной проверки для Telegram Stars"""
    user_id = pre_checkout_query.from_user.id
    payload = pre_checkout_query.invoice_payload

    lang = await services.get_user_lang(user_id)

    # Извлекаем payment_id из payload
    payment_id = _extract_payment_id_from_payload(payload)
    if not payment_id:
        logger.warning(f"Невалидный payload: {payload}")
        await pre_checkout_query.answer(ok=False, error_message=tr(lang, "stars_bot_invalid_payload"))
        return

    try:
        # Проверяем, что платеж существует и еще не завершен
        payment = await services.get_payment_by_id(payment_id)
        if not payment:
            logger.warning(f"Платеж {payment_id} не найден в БД")
            await pre_checkout_query.answer(ok=False, error_message=tr(lang, "stars_bot_payment_not_found"))
            return

        if payment.status == "completed":
            logger.warning(f"Платеж {payment_id} уже завершен")
            await pre_checkout_query.answer(ok=False, error_message=tr(lang, "stars_bot_payment_already_processed"))
            return

        # Подтверждаем платеж
        await pre_checkout_query.answer(ok=True)

    except Exception as e:
        logger.error(f"Ошибка при обработке pre_checkout_query: {e}", exc_info=True)
        await pre_checkout_query.answer(ok=False, error_message=tr(lang, "stars_bot_payment_error_generic"))


@dp.message(F.successful_payment)
async def on_successful_payment(msg: Message) -> None:
    """Обработчик успешной оплаты через Telegram Stars"""
    payment = msg.successful_payment
    payload = payment.invoice_payload

    # Извлекаем payment_id из payload
    payment_id = _extract_payment_id_from_payload(payload)
    if not payment_id:
        logger.warning(f"Невалидный payload: {payload}")
        return

    try:
        # Получаем данные платежа из БД
        payment_data = await services.get_payment_by_id(payment_id)
        if not payment_data:
            logger.error(f"Payment {payment_id} not found in database")
            return

        # Проверяем, что это платеж через звезды
        if payment_data.payment_provider != "stars":
            logger.warning(
                f"Payment {payment_id} is not a stars payment, provider={payment_data.payment_provider}"
            )
            return

        user_id = payment_data.user_id
        amount = payment_data.amount
        stars_amount = payment.total_amount

        # Обрабатываем успешный платеж (передаем уже загруженные данные платежа)
        success, updated_payment_data = await services.process_payment_success(
            payment_id,
            user_id,
            amount,
            stars_amount,
            payment_data=payment_data,
        )
        if not success:
            logger.error("Не удалось обработать платеж %s", payment_id)
            return

        # Отправляем сообщение об успешном пополнении пользователю
        lang = await services.get_user_lang(user_id)
        success_message = tr(lang, "stars_bot_payment_success", amount=amount, stars_amount=stars_amount)
        await msg.bot.send_message(
            chat_id=user_id,
            text=success_message,
            parse_mode="HTML",
        )
        logger.info("✅ Отправлено сообщение об успешном пополнении пользователю %s", user_id)

        # Уведомляем Managa API об успешной оплате
        await send_stars_payment_callback(payment_id)

    except Exception as e:
        logger.error(f"Ошибка обработки successful_payment: {e}", exc_info=True)


@dp.message(CommandStart())
async def cmd_start(msg: Message, command: CommandObject) -> None:
    args = (command.args or "").strip() if command else ""
    if not args:
        return

    user_id = msg.from_user.id
    lang = await services.get_user_lang(user_id)

    try:
        payment_data = await services.get_payment_by_external_id(args, payment_provider="stars")
        if not payment_data:
            await msg.answer(tr(lang, "stars_bot_payment_not_found"), parse_mode="HTML")
            return

        if payment_data.status == "completed":
            await msg.answer(tr(lang, "stars_bot_payment_already_processed"), parse_mode="HTML")
            return

        stars_amount = get_stars_amount_for_credits(payment_data.amount)
        invoice_data = await transport.create_invoice_link(
            payment_data.id,
            payment_data.amount,
            lang,
            stars_amount=stars_amount,
        )

        if not invoice_data:
            await msg.answer(tr(lang, "stars_bot_payment_error", payment_id=payment_data.id), parse_mode="HTML")
            return

        invoice_link, _ = invoice_data
        message_text = tr(lang, "stars_bot_payment_created", amount=payment_data.amount, stars_amount=stars_amount)
        keyboard = build_payment_inline_keyboard(invoice_link, lang)

        await msg.answer(message_text, reply_markup=keyboard.as_markup(), parse_mode="HTML")
    except Exception as e:
        logger.error("Ошибка обработки /start с external_payment_id=%s: %s", args, e, exc_info=True)
        await msg.answer(tr(lang, "stars_bot_payment_error_generic"), parse_mode="HTML")


@dp.callback_query()
async def handle_callback_query(callback: CallbackQuery) -> None:
    """Обработчик callback query для inline кнопок"""
    await callback.answer()
