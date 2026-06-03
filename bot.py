import asyncio
import json
import logging
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import (
    Message, CallbackQuery,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.filters import CommandStart, Command

import database as db
from config import BOT_TOKEN, ADMIN_ID, DELIVERY_ZONE

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
router = Router()

# ── States ─────────────────────────────────────────────────
class OrderState(StatesGroup):
    browsing   = State()
    getting_name  = State()
    getting_phone = State()
    getting_location = State()
    confirming = State()

# ── Helpers ────────────────────────────────────────────────
def main_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🍽 Menyu")],
            [KeyboardButton(text="🛒 Savatcha"), KeyboardButton(text="📋 Zakazlarim")],
        ],
        resize_keyboard=True
    )

def categories_kb():
    cats = db.get_categories()
    buttons = []
    for cat in cats:
        buttons.append([InlineKeyboardButton(
            text=f"{cat['emoji']} {cat['name']}",
            callback_data=f"cat_{cat['id']}"
        )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def items_kb(category_id, cart: dict):
    items = db.get_items_by_category(category_id)
    buttons = []
    for item in items:
        qty = cart.get(str(item['id']), {}).get('qty', 0)
        label = f"{item['name']} — {item['price']:,} so'm"
        if qty:
            label += f" ({qty} ta ✅)"
        buttons.append([InlineKeyboardButton(
            text=label,
            callback_data=f"item_{item['id']}"
        )])
    buttons.append([InlineKeyboardButton(text="🔙 Kategoriyalar", callback_data="back_cats")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def item_detail_kb(item_id, cart: dict):
    qty = cart.get(str(item_id), {}).get('qty', 0)
    row = []
    if qty:
        row = [
            InlineKeyboardButton(text="➖", callback_data=f"dec_{item_id}"),
            InlineKeyboardButton(text=f"{qty} ta", callback_data="noop"),
            InlineKeyboardButton(text="➕", callback_data=f"inc_{item_id}"),
        ]
    else:
        row = [InlineKeyboardButton(text="🛒 Savatga qo'sh", callback_data=f"inc_{item_id}")]
    return InlineKeyboardMarkup(inline_keyboard=[
        row,
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data=f"cat_{db.get_item(item_id)['category_id']}")]
    ])

def cart_summary(cart: dict) -> str:
    if not cart:
        return "Savatcha bo'sh 🛒"
    lines = ["🛒 *Savatchadagi taomlar:*\n"]
    total = 0
    for item_id, info in cart.items():
        subtotal = info['price'] * info['qty']
        total += subtotal
        lines.append(f"• {info['name']} × {info['qty']} = {subtotal:,} so'm")
    lines.append(f"\n💰 *Jami: {total:,} so'm*")
    return "\n".join(lines)

def cart_total(cart: dict) -> int:
    return sum(v['price'] * v['qty'] for v in cart.values())

def phone_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)]],
        resize_keyboard=True, one_time_keyboard=True
    )

def location_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📍 Lokatsiyamni yuborish", request_location=True)]],
        resize_keyboard=True, one_time_keyboard=True
    )

def confirm_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="confirm_order"),
            InlineKeyboardButton(text="❌ Bekor qilish", callback_data="cancel_order"),
        ]
    ])

# ── /start ─────────────────────────────────────────────────
@router.message(CommandStart())
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    await state.set_state(OrderState.browsing)
    await state.update_data(cart={})
    await msg.answer(
        f"🍽 *Xush kelibsiz!*\n\n"
        f"Bizning restoran botiga xush kelibsiz.\n"
        f"📍 Yetkazib berish: *{DELIVERY_ZONE}*\n\n"
        f"Pastdagi tugmalardan foydalaning:",
        reply_markup=main_menu_kb(),
        parse_mode="Markdown"
    )

# ── Menyu ──────────────────────────────────────────────────
@router.message(F.text == "🍽 Menyu")
async def show_menu(msg: Message, state: FSMContext):
    cats = db.get_categories()
    if not cats:
        await msg.answer("Hozircha menyu mavjud emas. Tez orada qo'shiladi! 🙏")
        return
    await msg.answer("📂 *Kategoriyani tanlang:*", reply_markup=categories_kb(), parse_mode="Markdown")

@router.callback_query(F.data == "back_cats")
async def back_to_cats(cb: CallbackQuery):
    await cb.message.edit_text("📂 *Kategoriyani tanlang:*", reply_markup=categories_kb(), parse_mode="Markdown")

@router.callback_query(F.data.startswith("cat_"))
async def show_category(cb: CallbackQuery, state: FSMContext):
    cat_id = int(cb.data.split("_")[1])
    data = await state.get_data()
    cart = data.get("cart", {})
    items = db.get_items_by_category(cat_id)
    if not items:
        await cb.answer("Bu kategoriyada taom yo'q", show_alert=True)
        return
    cat = next((c for c in db.get_categories() if c['id'] == cat_id), None)
    await cb.message.edit_text(
        f"{cat['emoji']} *{cat['name']}*\n\nQuyidagi taomlardan birini tanlang:",
        reply_markup=items_kb(cat_id, cart),
        parse_mode="Markdown"
    )

@router.callback_query(F.data.startswith("item_"))
async def show_item(cb: CallbackQuery, state: FSMContext):
    item_id = int(cb.data.split("_")[1])
    item = db.get_item(item_id)
    data = await state.get_data()
    cart = data.get("cart", {})
    desc = item['description'] or ""
    text = (
        f"*{item['name']}*\n"
        f"{desc}\n\n"
        f"💰 Narx: *{item['price']:,} so'm*"
    )
    await cb.message.edit_text(text, reply_markup=item_detail_kb(item_id, cart), parse_mode="Markdown")

@router.callback_query(F.data.startswith("inc_"))
async def inc_item(cb: CallbackQuery, state: FSMContext):
    item_id = int(cb.data.split("_")[1])
    item = db.get_item(item_id)
    data = await state.get_data()
    cart = data.get("cart", {})
    key = str(item_id)
    if key in cart:
        cart[key]['qty'] += 1
    else:
        cart[key] = {'name': item['name'], 'price': item['price'], 'qty': 1}
    await state.update_data(cart=cart)
    desc = item['description'] or ""
    text = (
        f"*{item['name']}*\n"
        f"{desc}\n\n"
        f"💰 Narx: *{item['price']:,} so'm*"
    )
    await cb.message.edit_text(text, reply_markup=item_detail_kb(item_id, cart), parse_mode="Markdown")
    await cb.answer("✅ Qo'shildi")

@router.callback_query(F.data.startswith("dec_"))
async def dec_item(cb: CallbackQuery, state: FSMContext):
    item_id = int(cb.data.split("_")[1])
    data = await state.get_data()
    cart = data.get("cart", {})
    key = str(item_id)
    if key in cart:
        cart[key]['qty'] -= 1
        if cart[key]['qty'] <= 0:
            del cart[key]
    await state.update_data(cart=cart)
    item = db.get_item(item_id)
    desc = item['description'] or ""
    text = (
        f"*{item['name']}*\n"
        f"{desc}\n\n"
        f"💰 Narx: *{item['price']:,} so'm*"
    )
    await cb.message.edit_text(text, reply_markup=item_detail_kb(item_id, cart), parse_mode="Markdown")

@router.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery):
    await cb.answer()

# ── Savatcha ───────────────────────────────────────────────
@router.message(F.text == "🛒 Savatcha")
async def show_cart(msg: Message, state: FSMContext):
    data = await state.get_data()
    cart = data.get("cart", {})
    if not cart:
        await msg.answer("Savatcha bo'sh. Avval menyu orqali taom tanlang 🍽")
        return
    total = cart_total(cart)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Zakaz berish", callback_data="start_order")],
        [InlineKeyboardButton(text="🗑 Savatchani tozalash", callback_data="clear_cart")],
    ])
    await msg.answer(cart_summary(cart) + f"\n\n*Jami: {total:,} so'm*", reply_markup=kb, parse_mode="Markdown")

@router.callback_query(F.data == "clear_cart")
async def clear_cart(cb: CallbackQuery, state: FSMContext):
    await state.update_data(cart={})
    await cb.message.edit_text("🗑 Savatcha tozalandi.")

# ── Zakaz jarayoni ─────────────────────────────────────────
@router.callback_query(F.data == "start_order")
async def start_order(cb: CallbackQuery, state: FSMContext):
    await cb.message.answer("📝 *Ismingizni kiriting:*", reply_markup=ReplyKeyboardRemove(), parse_mode="Markdown")
    await state.set_state(OrderState.getting_name)

@router.message(OrderState.getting_name)
async def get_name(msg: Message, state: FSMContext):
    await state.update_data(customer_name=msg.text.strip())
    await msg.answer("📱 *Telefon raqamingizni yuboring:*", reply_markup=phone_kb(), parse_mode="Markdown")
    await state.set_state(OrderState.getting_phone)

@router.message(OrderState.getting_phone, F.contact)
async def get_phone_contact(msg: Message, state: FSMContext):
    phone = msg.contact.phone_number
    await state.update_data(phone=phone)
    await msg.answer(
        f"✅ Raqam saqlandi: `{phone}`\n\n"
        f"📍 Endi *lokatsiyangizni* yuboring\n"
        f"(Faqat *{DELIVERY_ZONE}* ga yetkazib beramiz):",
        reply_markup=location_kb(),
        parse_mode="Markdown"
    )
    await state.set_state(OrderState.getting_location)

@router.message(OrderState.getting_phone, F.text)
async def get_phone_text(msg: Message, state: FSMContext):
    phone = msg.text.strip()
    await state.update_data(phone=phone)
    await msg.answer(
        f"✅ Raqam saqlandi: `{phone}`\n\n"
        f"📍 Endi *lokatsiyangizni* yuboring:",
        reply_markup=location_kb(),
        parse_mode="Markdown"
    )
    await state.set_state(OrderState.getting_location)

@router.message(OrderState.getting_location, F.location)
async def get_location(msg: Message, state: FSMContext):
    lat = msg.location.latitude
    lon = msg.location.longitude
    await state.update_data(lat=lat, lon=lon)

    data = await state.get_data()
    cart = data.get("cart", {})
    total = cart_total(cart)

    summary = (
        f"📋 *Zakaz ma'lumotlari:*\n\n"
        f"👤 Ism: *{data['customer_name']}*\n"
        f"📱 Tel: `{data['phone']}`\n"
        f"📍 Lokatsiya: yuborildi ✅\n\n"
        + cart_summary(cart) +
        f"\n\n💰 *Jami: {total:,} so'm*\n\n"
        f"Tasdiqlaysizmi?"
    )
    await msg.answer(summary, reply_markup=confirm_kb(), parse_mode="Markdown")
    await state.set_state(OrderState.confirming)

@router.callback_query(OrderState.confirming, F.data == "confirm_order")
async def confirm_order(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    cart = data.get("cart", {})
    total = cart_total(cart)
    items_json = json.dumps(cart, ensure_ascii=False)

    order_id = db.create_order(
        user_id=cb.from_user.id,
        user_name=data.get("customer_name"),
        phone=data.get("phone"),
        address=f"{DELIVERY_ZONE}",
        lat=data.get("lat"),
        lon=data.get("lon"),
        items=items_json,
        total=total
    )

    # Foydalanuvchiga
    await cb.message.edit_text(
        f"✅ *Zakaz #{order_id} qabul qilindi!*\n\n"
        f"Tez orada siz bilan bog'lanamiz 🚀\n"
        f"Taxminiy vaqt: *30-60 daqiqa*",
        parse_mode="Markdown"
    )
    await state.update_data(cart={})
    await cb.message.answer("Bosh menyu:", reply_markup=main_menu_kb())

    # Adminga xabar
    items_text = "\n".join([f"  • {v['name']} × {v['qty']} = {v['price']*v['qty']:,} so'm" for v in cart.values()])
    admin_text = (
        f"🔔 *YANGI ZAKAZ #{order_id}*\n\n"
        f"👤 Ism: *{data['customer_name']}*\n"
        f"📱 Tel: `{data['phone']}`\n"
        f"🔗 Telegram: @{cb.from_user.username or 'yo\'q'} (ID: {cb.from_user.id})\n\n"
        f"🍽 *Taomlar:*\n{items_text}\n\n"
        f"💰 *Jami: {total:,} so'm*\n"
        f"📍 Lokatsiya: pastda 👇"
    )
    await bot.send_message(ADMIN_ID, admin_text, parse_mode="Markdown")

    # Lokatsiyani adminga
    await bot.send_location(ADMIN_ID, latitude=data['lat'], longitude=data['lon'])

    # Admin boshqaruv tugmalari
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Qabul qilindi", callback_data=f"adm_accept_{order_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"adm_reject_{order_id}"),
        ],
        [InlineKeyboardButton(text="🚚 Yo'lda", callback_data=f"adm_delivery_{order_id}")],
        [InlineKeyboardButton(text="✔️ Yetkazildi", callback_data=f"adm_done_{order_id}")],
    ])
    await bot.send_message(ADMIN_ID, f"📦 Zakaz #{order_id} boshqaruvi:", reply_markup=admin_kb)

    await state.set_state(OrderState.browsing)

@router.callback_query(OrderState.confirming, F.data == "cancel_order")
async def cancel_order_cb(cb: CallbackQuery, state: FSMContext):
    await cb.message.edit_text("❌ Zakaz bekor qilindi.")
    await state.set_state(OrderState.browsing)
    await cb.message.answer("Bosh menyu:", reply_markup=main_menu_kb())

# ── Admin zakaz boshqaruvi ─────────────────────────────────
STATUS_MAP = {
    "accept":   ("✅ Qabul qilindi", "qabul qilindi"),
    "reject":   ("❌ Rad etildi",    "rad etildi"),
    "delivery": ("🚚 Yo'lda",        "yo'lda"),
    "done":     ("✔️ Yetkazildi",    "yetkazildi"),
}

@router.callback_query(F.data.startswith("adm_"))
async def admin_order_action(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID:
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    parts = cb.data.split("_")
    action = parts[1]
    order_id = int(parts[2])

    label, status = STATUS_MAP.get(action, ("?", "?"))
    db.update_order_status(order_id, status)
    await cb.answer(f"Zakaz #{order_id}: {label}")
    await cb.message.edit_text(f"📦 Zakaz #{order_id} — *{label}*", parse_mode="Markdown")

# ── Zakazlarim ─────────────────────────────────────────────
@router.message(F.text == "📋 Zakazlarim")
async def my_orders(msg: Message):
    conn = __import__('database').get_conn()
    rows = conn.execute(
        "SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC LIMIT 5",
        (msg.from_user.id,)
    ).fetchall()
    conn.close()
    if not rows:
        await msg.answer("Sizda hali zakaz yo'q 🛒")
        return
    text = "📋 *So'nggi zakazlaringiz:*\n\n"
    for r in rows:
        text += (
            f"*#{r['id']}* — {r['status'].upper()}\n"
            f"💰 {r['total_price']:,} so'm | 🕐 {r['created_at'][:16]}\n\n"
        )
    await msg.answer(text, parse_mode="Markdown")

# ── Main ───────────────────────────────────────────────────
async def main():
    db.init_db()
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())