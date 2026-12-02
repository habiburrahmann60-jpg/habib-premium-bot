
import os
import json
import re
import time
import secrets
from datetime import datetime

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# ============== SETTINGS ==============

TOKEN = "8911769968:AAEuqb9NpVvmKzHQbT9BjAUbdma-KQBd7wA"
ADMIN_ID = 8399743733
DATA_FILE = "bot_data.json"

OTP_EXPIRY = 300
MAX_ATTEMPTS = 5

COUNTRIES = {
    "🇧🇩 Bangladesh": "BD",
    "🇹🇳 Tunisia": "TN",
    "🇲🇼 Malawi": "MW",
    "🇱🇾 Libya": "LY",
    "🇹🇬 Togo": "TG",
    "🇲🇱 Mali": "ML",
    "🇧🇯 Benin": "BJ",
    "🇸🇳 Senegal": "SN",
    "🇲🇾 Malaysia": "MY",
}

# ============== DATABASE ==============

def load_data():
    default = {
        "stock": {},
        "balance": {},
        "history": [],
        "withdrawals": [],
        "users": [],
        "otp_requests": 0,
        "otp_verified": 0
    }

    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)

            for key, value in default.items():
                saved.setdefault(key, value)

            return saved

        except (ValueError, OSError):
            print("Database error.")

    return default


data = load_data()


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def is_admin(uid):
    return uid == ADMIN_ID


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ============== KEYBOARD ==============

def main_keyboard(uid):
    buttons = [
        ["🔐 Demo OTP", "✅ Verify OTP"],
        ["📱 Get Demo 3", "📱 Get Demo 10"],
        ["🌍 Change Country", "📦 Available Stock"],
        ["💰 My Balance", "💸 Withdraw Funds"],
        ["📊 Statistics", "📜 Stock History"]
    ]

    if is_admin(uid):
        buttons.append(["👑 Admin Panel"])

    return ReplyKeyboardMarkup(
        buttons,
        resize_keyboard=True
    )


# ============== START ==============

async def start(update, context):
    uid = update.effective_user.id

    if uid not in data["users"]:
        data["users"].append(uid)
        data["balance"][str(uid)] = 100
        save_data()

    context.user_data["country"] = "BD"

    await update.message.reply_text(
        "🎉 Welcome to Habib Premium Bot!\n\n"
        "🔐 Demo OTP Verification Available\n"
        "📦 Demo Stock Available\n\n"
        "⚠️ Demo Mode: No real SMS is sent.",
        reply_markup=main_keyboard(uid)
    )


# ============== DEMO OTP ==============

async def request_otp(update, context):
    uid = update.effective_user.id

    current = time.time()
    old_otp = context.user_data.get("otp_expiry", 0)

    if context.user_data.get("otp") and current < old_otp:
        await update.message.reply_text(
            "⏳ An OTP is already active.\n"
            "Please verify it first."
        )
        return

    otp = str(secrets.randbelow(900000) + 100000)

    context.user_data["otp"] = otp
    context.user_data["otp_expiry"] = current + OTP_EXPIRY
    context.user_data["otp_attempts"] = 0

    data["otp_requests"] += 1
    save_data()

    await update.message.reply_text(
        "🔐 DEMO OTP GENERATED\n\n"
        f"Your Demo OTP: {otp}\n\n"
        "⏳ Validity: 5 Minutes\n"
        "🔢 Maximum Attempts: 5\n\n"
        "⚠️ TEST ONLY - No SMS was sent."
    )


async def verify_otp(update, context):
    if not context.user_data.get("otp"):
        await update.message.reply_text(
            "❌ No active OTP!\n"
            "First select 🔐 Demo OTP."
        )
        return

    context.user_data["waiting_otp"] = True

    await update.message.reply_text(
        "🔢 Enter your 6-digit Demo OTP:"
    )


async def check_otp(update, context):
    uid = update.effective_user.id
    entered = update.message.text.strip()

    if not context.user_data.get("waiting_otp"):
        return False

    otp = context.user_data.get("otp")
    expiry = context.user_data.get("otp_expiry", 0)

    if not otp:
        context.user_data["waiting_otp"] = False
        return False

    if time.time() > expiry:
        context.user_data.pop("otp", None)
        context.user_data["waiting_otp"] = False

        await update.message.reply_text(
            "⌛ OTP Expired!\n"
            "Please request a new Demo OTP."
        )
        return True

    if not re.fullmatch(r"[0-9]{6}", entered):
        await update.message.reply_text(
            "❌ Enter a valid 6-digit OTP."
        )
        return True

    attempts = context.user_data.get("otp_attempts", 0) + 1
    context.user_data["otp_attempts"] = attempts

    if entered == otp:
        context.user_data.pop("otp", None)
        context.user_data.pop("otp_expiry", None)
        context.user_data.pop("waiting_otp", None)
        context.user_data.pop("otp_attempts", None)

        data["otp_verified"] += 1
        save_data()

        await update.message.reply_text(
            "✅ DEMO VERIFICATION SUCCESSFUL!\n\n"
            "Your test account is verified.",
            reply_markup=main_keyboard(uid)
        )

        return True

    if attempts >= MAX_ATTEMPTS:
        context.user_data.pop("otp", None)
        context.user_data.pop("otp_expiry", None)
        context.user_data.pop("waiting_otp", None)
        context.user_data.pop("otp_attempts", None)

        await update.message.reply_text(
            "❌ Maximum attempts reached.\n"
            "Request a new Demo OTP."
        )
        return True

    await update.message.reply_text(
        f"❌ Incorrect OTP!\n"
        f"Attempts remaining: {MAX_ATTEMPTS - attempts}"
    )

    return True


# ============== COUNTRY ==============

async def country_menu(update, context):
    buttons = [[name] for name in COUNTRIES]

    await update.message.reply_text(
        "🌍 Select Country:",
        reply_markup=ReplyKeyboardMarkup(
            buttons,
            resize_keyboard=True
        )
    )


async def select_country(update, context):
    name = update.message.text

    if name in COUNTRIES:
        context.user_data["country"] = COUNTRIES[name]

        await update.message.reply_text(
            f"Selected Country: {name}",
            reply_markup=main_keyboard(
                update.effective_user.id
            )
        )


# ============== DEMO STOCK ==============

def valid_demo_id(item):
    return bool(re.fullmatch(r"[0-9]+", item.strip()))


async def get_stock(update, context, count):
    uid = update.effective_user.id
    country = context.user_data.get("country", "BD")

    stock = data["stock"].setdefault(country, [])

    if len(stock) < count:
        await update.message.reply_text(
            f"❌ Not enough Demo Stock!\n"
            f"Available: {len(stock)}"
        )
        return

    selected = stock[:count]
    del stock[:count]

    data["history"].append({
        "user": uid,
        "country": country,
        "items": selected,
        "time": now()
    })

    save_data()

    numbers = "\n".join(
        f"<code>{item}</code>" for item in selected
    )

    await update.message.reply_text(
        "🎉 Your Demo IDs:\n\n"
        + numbers
        + f"\n\n📦 Available Stock: {len(stock)}",
        parse_mode="HTML",
        reply_markup=main_keyboard(uid)
    )


# ============== AVAILABLE STOCK ==============

async def available_stock(update, context):
    text = "📦 AVAILABLE DEMO STOCK\n\n"

    for country, stock in data["stock"].items():
        text += f"{country}: {len(stock)} IDs\n"

    await update.message.reply_text(text)


# ============== BALANCE ==============

async def balance(update, context):
    uid = str(update.effective_user.id)
    amount = data["balance"].get(uid, 100)

    await update.message.reply_text(
        f"💰 Demo Balance: {amount} Coins"
    )


# ============== WITHDRAW ==============

async def withdraw(update, context):
    uid = update.effective_user.id

    data["withdrawals"].append({
        "user": uid,
        "status": "Pending Demo Request",
        "time": now()
    })

    save_data()

    await update.message.reply_text(
        "✅ Demo Withdraw Request Submitted!\n"
        "No real money is transferred."
    )


# ============== STATISTICS ==============

async def statistics(update, context):
    total = sum(
        len(stock) for stock in data["stock"].values()
    )

    await update.message.reply_text(
        "📊 BOT STATISTICS\n\n"
        f"👥 Users: {len(data['users'])}\n"
        f"📦 Demo IDs: {total}\n"
        f"🔐 OTP Requests: {data['otp_requests']}\n"
        f"✅ OTP Verified: {data['otp_verified']}\n"
        f"📜 History: {len(data['history'])}\n"
        f"💸 Requests: {len(data['withdrawals'])}"
    )


# ============== HISTORY ==============

async def history(update, context):
    uid = update.effective_user.id

    records = [
        item for item in data["history"]
        if item["user"] == uid
    ]

    if not records:
        await update.message.reply_text("No history found.")
        return

    text = "📜 YOUR DEMO HISTORY\n\n"

    for item in records[-10:]:
        text += (
            f"Country: {item['country']}\n"
            f"IDs: {len(item['items'])}\n"
            f"Time: {item['time']}\n\n"
        )

    await update.message.reply_text(text)


# ============== ADMIN PANEL ==============

async def admin_panel(update, context):
    if not is_admin(update.effective_user.id):
        return

    buttons = [
        ["➕ Add Demo Stock"],
        ["🗑️ Delete Demo Stock"],
        ["📦 Available Stock"],
        ["📊 Statistics"],
        ["📜 All History"],
        ["🏠 Main Menu"]
    ]

    await update.message.reply_text(
        "👑 HABIB ADMIN PANEL",
        reply_markup=ReplyKeyboardMarkup(
            buttons,
            resize_keyboard=True
        )
    )


async def add_stock(update, context):
    if not is_admin(update.effective_user.id):
        return

    context.user_data["admin_action"] = "add"

    await update.message.reply_text(
        "Country Code লিখুন:\n"
        "BD / TN / MW / LY / TG / ML / BJ / SN / MY"
    )


async def delete_stock(update, context):
    if not is_admin(update.effective_user.id):
        return

    context.user_data["admin_action"] = "delete"

    await update.message.reply_text(
        "যে Demo ID মুছতে চান সেটি লিখুন।"
    )


async def admin_input(update, context):
    if not is_admin(update.effective_user.id):
        return False

    action = context.user_data.get("admin_action")

    if not action:
        return False

    value = update.message.text.strip()

    if action == "add":
        country = value.upper()

        if country not in COUNTRIES.values():
            await update.message.reply_text(
                "❌ Invalid Country Code!"
            )
            return True

        context.user_data["add_country"] = country
        context.user_data["admin_action"] = "add_ids"

        await update.message.reply_text(
            "Demo ID লিখুন। এক লাইনে একটি করে:"
        )
        return True

    if action == "add_ids":
        country = context.user_data.get("add_country")
        stock = data["stock"].setdefault(country, [])

        all_stock = [
            item
            for items in data["stock"].values()
            for item in items
        ]

        added = duplicate = invalid = 0

        for item in value.splitlines():
            item = item.strip()

            if not item:
                continue

            if not valid_demo_id(item):
                invalid += 1
            elif item in all_stock:
                duplicate += 1
            else:
                stock.append(item)
                all_stock.append(item)
                added += 1

        save_data()

        context.user_data.pop("admin_action", None)
        context.user_data.pop("add_country", None)

        await update.message.reply_text(
            f"✅ Added: {added}\n"
            f"♻️ Duplicate: {duplicate}\n"
            f"❌ Invalid: {invalid}\n"
            f"📦 Total Stock: {len(stock)}"
        )
        return True

    if action == "delete":
        removed = 0

        for stock in data["stock"].values():
            while value in stock:
                stock.remove(value)
                removed += 1

        save_data()
        context.user_data.pop("admin_action", None)

        await update.message.reply_text(
            "✅ Demo ID deleted!"
            if removed else "❌ ID not found."
        )
        return True

    return False


async def all_history(update, context):
    if not is_admin(update.effective_user.id):
        return

    if not data["history"]:
        await update.message.reply_text("No history found.")
        return

    text = "📜 ALL DEMO HISTORY\n\n"

    for item in data["history"][-15:]:
        text += (
            f"User: {item['user']}\n"
            f"Country: {item['country']}\n"
            f"IDs: {len(item['items'])}\n"
            f"Time: {item['time']}\n\n"
        )

    await update.message.reply_text(text)


# ============== MESSAGE HANDLER ==============

async def messages(update, context):
    uid = update.effective_user.id
    msg = update.message.text.strip()

    if await check_otp(update, context):
        return

    if await admin_input(update, context):
        return

    if msg == "🔐 Demo OTP":
        await request_otp(update, context)

    elif msg == "✅ Verify OTP":
        await verify_otp(update, context)

    elif msg == "📱 Get Demo 3":
        await get_stock(update, context, 3)

    elif msg == "📱 Get Demo 10":
        await get_stock(update, context, 10)

    elif msg == "🌍 Change Country":
        await country_menu(update, context)

    elif msg in COUNTRIES:
        await select_country(update, context)

    elif msg == "📦 Available Stock":
        await available_stock(update, context)

    elif msg == "💰 My Balance":
        await balance(update, context)

    elif msg == "💸 Withdraw Funds":
        await withdraw(update, context)

    elif msg == "📊 Statistics":
        await statistics(update, context)

    elif msg == "📜 Stock History":
        await history(update, context)

    elif msg == "👑 Admin Panel":
        await admin_panel(update, context)

    elif msg == "➕ Add Demo Stock":
        await add_stock(update, context)

    elif msg == "🗑️ Delete Demo Stock":
        await delete_stock(update, context)

    elif msg == "📜 All History":
        await all_history(update, context)

    elif msg == "🏠 Main Menu":
        context.user_data.pop("admin_action", None)

        await update.message.reply_text(
            "🏠 Main Menu",
            reply_markup=main_keyboard(uid)
        )


# ============== RUN BOT ==============

def main():
    if not TOKEN:
        print("BOT_TOKEN set করা হয়নি!")
        return

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            messages
        )
    )

    print("Habib Premium Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
  
