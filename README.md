# habib-premium-bot
Habib Premium Telegram Bot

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

TOKEN = "9292133405:AAEVWug4PbTq0eUetlwWCNCIksbLZFEYIaU"
ADMIN_ID = 8399743733
DATA_FILE = "bot_data.json"

OTP_EXPIRY = 300
MAX_ATTEMPTS = 5

COUNTRIES = {
    "🇧🇩 Bangladesh": ("BD", "+880"),
    "🇹🇳 Tunisia": ("TN", "+216"),
    "🇲🇼 Malawi": ("MW", "+265"),
    "🇱🇾 Libya": ("LY", "+218"),
    "🇹🇬 Togo": ("TG", "+228"),
    "🇲🇱 Mali": ("ML", "+223"),
    "🇧🇯 Benin": ("BJ", "+229"),
    "🇸🇳 Senegal": ("SN", "+221"),
    "🇲🇾 Malaysia": ("MY", "+60"),
}

COUNTRY_NAMES = {
    code: name for name, (code, prefix) in COUNTRIES.items()
}

# ============== DATABASE ==============

def load_data():
    default = {
        "stock": {},
        "balance": {},
        "history": [],
        "payments": [],
        "users": [],
        "claims": {},
        "referrals": {},
        "referred_by": {},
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


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def is_admin(uid):
    return uid == ADMIN_ID


# ============== KEYBOARDS ==============

def main_keyboard(uid):
    buttons = [
        ["📱 Get Demo 3", "📱 Get Demo 10"],
        ["🌍 Change Country", "📦 Available Stock"],
        ["📊 My Stats", "🏆 Leaderboard"],
        ["💰 My Balance", "💳 Demo Payments"],
        ["🎁 My Referral Link", "ℹ️ Help"],
        ["🔐 Demo OTP", "✅ Verify OTP"]
    ]

    if is_admin(uid):
        buttons.append(["👑 Admin Panel"])

    return ReplyKeyboardMarkup(
        buttons,
        resize_keyboard=True
    )


def admin_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["➕ Add Demo Stock"],
            ["🗑️ Delete Demo Stock"],
            ["📦 Available Stock"],
            ["📊 Statistics"],
            ["📜 All History"],
            ["🏠 Main Menu", "❌ Cancel"]
        ],
        resize_keyboard=True
    )


# ============== START & REFERRAL ==============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    args = context.args

    if uid not in data["users"]:
        data["users"].append(uid)
        data["balance"][str(uid)] = 100

        if args and args[0].startswith("ref_"):
            try:
                referrer = int(args[0][4:])

                if referrer != uid and referrer in data["users"]:
                    if str(uid) not in data["referred_by"]:
                        data["referred_by"][str(uid)] = referrer

                        key = str(referrer)
                        data["balance"][key] = (
                            data["balance"].get(key, 100) + 20
                        )

                        data["referrals"][key] = (
                            data["referrals"].get(key, 0) + 1
                        )

            except ValueError:
                pass

        save_data()

    context.user_data["country"] = "BD"

    await update.message.reply_text(
        "👑 WELCOME TO HABIB PREMIUM BOT\n\n"
        "📱 Demo Stock Available\n"
        "🔐 Demo OTP Verification\n"
        "💰 Demo Balance System\n\n"
        "⚠️ TEST MODE ONLY\n"
        "No real SMS or payments.",
        reply_markup=main_keyboard(uid)
    )


# ============== COUNTRY ==============

async def country_menu(update, context):
    buttons = [
        [name] for name in COUNTRIES
    ]

    buttons.append(["🏠 Main Menu"])

    await update.message.reply_text(
        "🌍 SELECT YOUR COUNTRY",
        reply_markup=ReplyKeyboardMarkup(
            buttons,
            resize_keyboard=True
        )
    )


async def select_country(update, context):
    name = update.message.text

    if name not in COUNTRIES:
        return

    code, prefix = COUNTRIES[name]
    context.user_data["country"] = code

    await update.message.reply_text(
        f"✅ Country Selected!\n\n"
        f"🌍 Country: {name}\n"
        f"🔢 Country Code: {prefix}",
        reply_markup=main_keyboard(
            update.effective_user.id
        )
    )


# ============== DEMO OTP ==============

async def request_otp(update, context):
    current = time.time()

    old_expiry = context.user_data.get("otp_expiry", 0)

    if context.user_data.get("otp") and current < old_expiry:
        await update.message.reply_text(
            "⏳ Demo OTP already active."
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
        "⚠️ TEST ONLY"
    )


async def verify_otp(update, context):
    if not context.user_data.get("otp"):
        await update.message.reply_text(
            "❌ No active Demo OTP!\n"
            "First select Demo OTP."
        )
        return

    context.user_data["waiting_otp"] = True

    await update.message.reply_text(
        "🔢 Enter your 6-digit Demo OTP:"
    )


async def check_otp(update, context):
    if not context.user_data.get("waiting_otp"):
        return False

    entered = update.message.text.strip()
    otp = context.user_data.get("otp")

    if not otp:
        context.user_data["waiting_otp"] = False
        return False

    if time.time() > context.user_data.get("otp_expiry", 0):
        context.user_data.pop("otp", None)
        context.user_data["waiting_otp"] = False

        await update.message.reply_text(
            "⌛ Demo OTP Expired!"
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
        for key in (
            "otp", "otp_expiry",
            "otp_attempts", "waiting_otp"
        ):
            context.user_data.pop(key, None)

        data["otp_verified"] += 1
        save_data()

        await update.message.reply_text(
            "✅ DEMO VERIFICATION SUCCESSFUL!\n\n"
            "Your test account is verified.",
            reply_markup=main_keyboard(
                update.effective_user.id
            )
        )
        return True

    if attempts >= MAX_ATTEMPTS:
        for key in (
            "otp", "otp_expiry",
            "otp_attempts", "waiting_otp"
        ):
            context.user_data.pop(key, None)

        await update.message.reply_text(
            "❌ Maximum attempts reached."
        )
        return True

    await update.message.reply_text(
        f"❌ Incorrect OTP!\n"
        f"Attempts remaining: {MAX_ATTEMPTS - attempts}"
    )

    return True


# ============== DEMO STOCK ==============

def valid_demo_id(item):
    return bool(
        re.fullmatch(
            r"(DEMO|TEST)-[A-Z0-9-]{3,30}",
            item.upper()
        )
    )


async def get_stock(update, context, count):
    uid = update.effective_user.id
    country = context.user_data.get("country", "BD")

    stock = data["stock"].setdefault(country, [])

    if len(stock) < count:
        await update.message.reply_text(
            "❌ Not Enough Demo Stock!\n\n"
            f"📦 Available: {len(stock)}"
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

    key = str(uid)
    data["claims"][key] = data["claims"].get(key, 0) + count

    save_data()

    name = COUNTRY_NAMES.get(country, country)

    numbers = "\n".join(
        f"<code>{item}</code>" for item in selected
    )

    await update.message.reply_text(
        "🎉 SUCCESS! YOU GOT DEMO IDs\n\n"
        f"🌍 Country: {name}\n"
        f"🔢 Country Code: {country}\n\n"
        f"📱 DEMO IDs:\n{numbers}\n\n"
        f"📊 Active Demo IDs: {len(stock)}",
        parse_mode="HTML",
        reply_markup=main_keyboard(uid)
    )


# ============== AVAILABLE STOCK ==============

async def available_stock(update, context):
    text = "📦 AVAILABLE DEMO STOCK\n\n"

    for name, (code, prefix) in COUNTRIES.items():
        count = len(data["stock"].get(code, []))
        text += f"{name}: {count}\n"

    await update.message.reply_text(text)


# ============== BALANCE ==============

async def balance(update, context):
    uid = str(update.effective_user.id)
    amount = data["balance"].get(uid, 100)

    await update.message.reply_text(
        f"💰 YOUR DEMO BALANCE\n\n"
        f"🪙 Coins: {amount}"
    )


# ============== PAYMENTS ==============

async def payments(update, context):
    uid = update.effective_user.id

    data["payments"].append({
        "user": uid,
        "status": "Pending Demo Request",
        "time": now()
    })

    save_data()

    await update.message.reply_text(
        "💳 DEMO PAYMENTS\n\n"
        "✅ Demo Payment Request Submitted!\n\n"
        "⚠️ No real money is transferred."
    )


# ============== MY STATS ==============

async def my_stats(update, context):
    uid = str(update.effective_user.id)

    claims = data["claims"].get(uid, 0)
    referrals = data["referrals"].get(uid, 0)
    coins = data["balance"].get(uid, 100)

    await update.message.reply_text(
        "📊 YOUR STATISTICS\n\n"
        f"📱 Demo IDs Used: {claims}\n"
        f"👥 Referrals: {referrals}\n"
        f"💰 Balance: {coins} Coins"
    )


# ============== LEADERBOARD ==============

async def leaderboard(update, context):
    ranking = sorted(
        data["claims"].items(),
        key=lambda x: x[1],
        reverse=True
    )[:10]

    text = "🏆 TOP USERS LEADERBOARD\n\n"

    if not ranking:
        text += "No activity yet."

    for i, (uid, count) in enumerate(ranking, 1):
        text += f"{i}. User {uid}: {count} Demo IDs\n"

    await update.message.reply_text(text)


# ============== REFERRAL ==============

async def referral(update, context):
    uid = update.effective_user.id
    bot = await context.bot.get_me()

    link = f"https://t.me/{bot.username}?start=ref_{uid}"

    await update.message.reply_text(
        "🎁 YOUR REFERRAL LINK\n\n"
        f"{link}\n\n"
        "👥 Invite friends using your link.\n"
        "🪙 Demo Reward: 20 Coins per valid referral."
    )


# ============== HELP ==============

async def help_menu(update, context):
    await update.message.reply_text(
        "ℹ️ HABIB PREMIUM BOT HELP\n\n"
        "📱 Get Demo 3 / 10: Get test IDs\n"
        "🌍 Change Country: Select country\n"
        "📦 Available Stock: View demo stock\n"
        "🔐 Demo OTP: Generate test OTP\n"
        "📊 My Stats: View your statistics\n"
        "🏆 Leaderboard: Top users\n"
        "💰 My Balance: View demo coins\n"
        "🎁 Referral: Invite friends\n\n"
        "⚠️ All features are for testing only."
    )


# ============== ADMIN PANEL ==============

async def admin_panel(update, context):
    if not is_admin(update.effective_user.id):
        return

    context.user_data.pop("admin_action", None)

    await update.message.reply_text(
        "👑 HABIB PREMIUM ADMIN PANEL",
        reply_markup=admin_keyboard()
    )


async def add_stock(update, context):
    if not is_admin(update.effective_user.id):
        return

    context.user_data["admin_action"] = "add"

    await update.message.reply_text(
        "🌍 Enter Country Code:\n\n"
        "BD / TN / MW / LY / TG / ML / BJ / SN / MY\n\n"
        "Cancel করতে /cancel লিখুন।"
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

        if country not in COUNTRY_NAMES:
            await update.message.reply_text(
                "❌ Invalid Country Code!\n"
                "BD / TN / MW / LY / TG / ML / BJ / SN / MY"
            )
            return True

        context.user_data["add_country"] = country
        context.user_data["admin_action"] = "add_ids"

        await update.message.reply_text(
            "Demo ID লিখুন।\n"
            "এক লাইনে একটি করে।\n\n"
            "Example:\n"
            "DEMO-TEST-001\n"
            "DEMO-TEST-002"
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
            item = item.strip().upper()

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
            f"📦 Total Stock: {len(stock)}",
            reply_markup=admin_keyboard()
        )
        return True

    if action == "delete":
        removed = 0

        for stock in data["stock"].values():
            while value.upper() in stock:
                stock.remove(value.upper())
                removed += 1

        save_data()
        context.user_data.pop("admin_action", None)

        await update.message.reply_text(
            "✅ Demo ID Deleted!"
            if removed else "❌ ID Not Found.",
            reply_markup=admin_keyboard()
        )
        return True

    return False


# ============== ADMIN HISTORY ==============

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
        f"💳 Demo Payments: {len(data['payments'])}"
    )


# ============== CANCEL ==============

async def cancel(update, context):
    context.user_data.pop("admin_action", None)
    context.user_data.pop("add_country", None)
    context.user_data.pop("waiting_otp", None)

    await update.message.reply_text(
        "❌ Current action cancelled.",
        reply_markup=main_keyboard(
            update.effective_user.id
        )
    )


# ============== MESSAGE HANDLER ==============

async def messages(update, context):
    uid = update.effective_user.id
    msg = update.message.text.strip()

    # Main menu buttons take priority over pending admin actions
    if msg in ("🏠 Main Menu", "❌ Cancel"):
        context.user_data.pop("admin_action", None)
        context.user_data.pop("add_country", None)
        context.user_data.pop("waiting_otp", None)

        await update.message.reply_text(
            "🏠 Main Menu",
            reply_markup=main_keyboard(uid)
        )
        return

    # Country selection
    if msg in COUNTRIES:
        context.user_data.pop("admin_action", None)
        context.user_data.pop("waiting_otp", None)
        await select_country(update, context)
        return

    # OTP verification
    if context.user_data.get("waiting_otp"):
        if await check_otp(update, context):
            return

    # Admin input
    if await admin_input(update, context):
        return

    # Main buttons
    if msg == "🔐 Demo OTP":
        await request_otp(update, context)

    elif msg == "✅ Verify OTP":
        await verify_otp(update, context)

    elif msg == "📱 Get Demo 3":
        await get_stock(update, context, 3)

    elif msg == "📱 Get Demo 10":
        await get_stock(update, context, 10)

    elif msg == "🌍 Change Country":
        context.user_data.pop("admin_action", None)
        await country_menu(update, context)

    elif msg == "📦 Available Stock":
        context.user_data.pop("admin_action", None)
        await available_stock(update, context)

    elif msg == "💰 My Balance":
        await balance(update, context)

    elif msg == "💳 Demo Payments":
        await payments(update, context)

    elif msg == "📊 My Stats":
        await my_stats(update, context)

    elif msg == "🏆 Leaderboard":
        await leaderboard(update, context)

    elif msg == "🎁 My Referral Link":
        await referral(update, context)

    elif msg == "ℹ️ Help":
        await help_menu(update, context)

    elif msg == "👑 Admin Panel":
        await admin_panel(update, context)

    elif msg == "➕ Add Demo Stock":
        await add_stock(update, context)

    elif msg == "🗑️ Delete Demo Stock":
        await delete_stock(update, context)

    elif msg == "📊 Statistics":
        await statistics(update, context)

    elif msg == "📜 All History":
        await all_history(update, context)


# ============== RUN BOT ==============

def main():
    if not TOKEN:
        print("ERROR: BOT_TOKEN is missing!")
        return

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))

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
    
