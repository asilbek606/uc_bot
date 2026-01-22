import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import config

# --- Configuration & Logging ---
logging.basicConfig(level=logging.INFO)

# Tokenni configdan olamiz
bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher()

# --- States ---
class OrderState(StatesGroup):
    waiting_for_amount = State()
    waiting_for_player_id = State()
    waiting_for_payment_screenshot = State()

# --- Keyboards ---
def get_uc_keyboard():
    kb = [
        [InlineKeyboardButton(text="60 UC - 10 000 so'm", callback_data="uc_60")],
        [InlineKeyboardButton(text="325 UC - 45 000 so'm", callback_data="uc_325")],
        [InlineKeyboardButton(text="660 UC - 90 000 so'm", callback_data="uc_660")],
        [InlineKeyboardButton(text="1800 UC - 240 000 so'm", callback_data="uc_1800")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

# --- Narxlar ---
UC_PRICES = {
    "60 UC": "120 so'm",
    "325 UC": "45 000 so'm",
    "660 UC": "90 000 so'm",
    "1800 UC": "240 000 so'm"
}

# --- Handlers ---

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Assalomu alaykum! PUBG UC botiga xush kelibsiz.\n"
        "Qancha UC xarid qilmoqchisiz? Quyidan tanlang:",
        reply_markup=get_uc_keyboard()
    )

@dp.message(Command("my_id"))
async def cmd_my_id(message: Message):
    """Foydalanuvchiga o'z ID sini bilishiga yordam beradi"""
    await message.answer(f"Sizning ID raqamingiz: `{message.from_user.id}`", parse_mode="Markdown")

@dp.callback_query(F.data.startswith("uc_"))
async def process_uc_selection(callback: CallbackQuery, state: FSMContext):
    uc_val = callback.data.split("_")[1]
    uc_amount = f"{uc_val} UC"
    price = UC_PRICES.get(uc_amount, "Noma'lum")
    
    await state.update_data(uc_amount=uc_amount, price=price)
    
    await callback.answer()
    await callback.message.answer(
        f"✅ **Siz tanladingiz:** {uc_amount}\n"
        f"💰 **Narxi:** {price}\n\n"
        f"🆔 **Iltimos, PUBG ID raqamingizni yozib yuboring:**",
        parse_mode="Markdown"
    )
    await state.set_state(OrderState.waiting_for_player_id)

@dp.message(OrderState.waiting_for_player_id)
async def process_player_id(message: Message, state: FSMContext):
    player_id = message.text
    await state.update_data(player_id=player_id)
    
    data = await state.get_data()
    uc_amount = data.get("uc_amount")
    price = data.get("price")
    
    await message.answer(
        f"📄 **Buyurtma ma'lumotlari:**\n"
        f"💎 **Mahsulot:** {uc_amount}\n"
        f"💰 **To'lov summasi:** {price}\n"
        f"🆔 **PUBG ID:** `{player_id}`\n\n"
        f"💳 **To'lov uchun karta:**\n"
        f"`{config.CARD_NUMBER}`\n\n"
        f"📸 **DIQQAT:** To'lov qilganingizdan so'ng, chekni (skrinshot) shu yerga yuboring.\n",
        parse_mode="Markdown"
    )
    await state.set_state(OrderState.waiting_for_payment_screenshot)

@dp.message(Command("check_admin"))
async def cmd_check_admin(message: Message):
    """Admin ID to'g'riligini tekshirish uchun"""
    current_id = message.from_user.id
    config_id = config.ADMIN_ID
    if str(current_id) == str(config_id):
        await message.answer(f"✅ Siz adminsiz! ID: `{current_id}` configuration bilan mos keldi.", parse_mode="Markdown")
    else:
        await message.answer(f"❌ Siz admin emassiz.\nSizning ID: `{current_id}`\nConfigdagi ID: `{config_id}`", parse_mode="Markdown")

@dp.message(OrderState.waiting_for_payment_screenshot, F.photo | F.document | F.text)
async def process_screenshot(message: Message, state: FSMContext):
    file_id = None
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.document and message.document.mime_type and message.document.mime_type.startswith('image/'):
        file_id = message.document.file_id
    
    if not file_id:
        await message.answer("📸 Iltimos, to'lov chekini rasm yoki skrinshot ko'rinishida yuboring.")
        return

    data = await state.get_data()
    uc_amount = data.get("uc_amount", "Noma'lum")
    player_id = data.get("player_id", "Noma'lum")
    price = data.get("price", "Noma'lum")
    
    user_name = message.from_user.full_name
    user_username = f"@{message.from_user.username}" if message.from_user.username else "Username yo'q"
    user_id = message.from_user.id
    
    caption = (
        f"🛒 **Yangi buyurtma!**\n\n"
        f"👤 **Foydalanuvchi:** {user_name} ({user_username})\n"
        f"🆔 **Telegram ID:** `{user_id}`\n"
        f"🎮 **PUBG Player ID:** `{player_id}`\n"
        f"💰 **Mahsulot:** {uc_amount}\n"
        f"💸 **Narxi:** {price}\n"
    )
    
    # Terminalga log chiqarish (Debug uchun)
    logging.info(f"BUYURTMA: User: {user_id}, PUBG ID: {player_id}, UC: {uc_amount}, Admin ID: {config.ADMIN_ID}")

    # 1. Foydalanuvchiga xabar
    await message.answer("✅ **Amalga oshirildi!**\n\nBuyurtmangiz qabul qilindi va adminga yuborildi. Tez orada UC hisobingizga tushiriladi.")

    # 2. Adminga yuborishga harakat
    try:
        await bot.send_photo(
            chat_id=int(config.ADMIN_ID),
            photo=file_id,
            caption=caption,
            parse_mode="Markdown"
        )
        logging.info("Adminga muvaffaqiyatli yuborildi.")
    except Exception as e:
        logging.error(f"Adminga yuborishda xatolik: {e}")
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Adminga yozish", url=config.ADMIN_LINK)]
        ])
        await message.answer(
            f"⚠️ Xatolik: {e}\nIltimos, chekni adminga o'zingiz yuboring.",
            reply_markup=kb
        )
    
    await state.clear()

@dp.message(OrderState.waiting_for_payment_screenshot)
async def process_screenshot_invalid(message: Message):
    await message.answer("📸 Iltimos, to'lov chekini rasm yoki skrinshot ko'rinishida yuboring.")

# --- Main ---
async def main():
    logging.info("Bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot to'xtatildi.")

