import re
import sqlite3
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)

# এখানে আপনার আসল বট টোকেন বসান
BOT_TOKEN = "9292133405:AAEVWug4PbTq0eUetlwWCNCIksbLZFEYIaU"

ADMIN_ID = 8399743733
OTP_GROUP_ID = -1001234567890
OTP_GROUP_URL = "https://t.me/your_otp_group"
OTP_REWARD = 0.80
NUMBERS_PER_REQUEST = 3
DB_PATH = "bot_data.db"

COUNTRIES = {
    "senegal": {"name": "🇸🇳 Senegal", "code": "+221"},
    "sl": {"name": "🇸🇱 Sierra Leone", "code": "+232"},
    "somalia": {"name": "🇸🇴 Somalia", "code": "+252"},
    "srilanka": {"name": "🇱🇰 Sri Lanka", "code": "+94"},
    "uzbek": {"name": "🇺🇿 Uzbekistan", "code": "+998"},
    "libya": {"name": "🇱🇾 Libya LDM", "code": "+218"},
}


def get_conn():
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance REAL DEFAULT 0.0,
            otp_count INTEGER DEFAULT 0,
            referrals INTEGER DEFAULT 0,
            referred_by INTEGER,
            selected_country TEXT DEFAULT 'libya'
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS numbers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_key TEXT NOT NULL,
            phone_number TEXT NOT NULL UNIQUE,
            is_used INTEGER DEFAULT 0,
            assigned_to INTEGER
        )
        """
    )
    conn.commit()
    conn.close()


def ensure_user(user_id: int, referrer_id: int | None = None):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    if not cur.fetchone():
        valid_ref = referrer_id if (referrer_id and referrer_id != user_id) else None
        cur.execute(
            "INSERT INTO users (user_id, referred_by) VALUES (?, ?)",
            (user_id, valid_ref),
        )
        if valid_ref:
            cur.execute("SELECT user_id FROM users WHERE user_id = ?", (valid_ref,))
            if cur.fetchone():
                cur.execute(
                    "UPDATE users SET referrals = referrals + 1 WHERE user_id = ?",
                    (valid_ref,),
                )
        conn.commit()
    conn.close()


def get_user(user_id: int):
    ensure_user(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT user_id, balance, otp_count, referrals, selected_country FROM users WHERE user_id = ?",
        (user_id,),
    )
    row = cur.fetchone()
    conn.close()
    return {
        "user_id": row[0],
        "balance": row[1],
        "otp_count": row[2],
        "referrals": row[3],
        "selected_country": row[4] if row[4] in COUNTRIES else "libya",
    }


def set_user_country(user_id: int, country_key: str):
    ensure_user(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET selected_country = ? WHERE user_id = ?",
        (country_key, user_id),
    )
    conn.commit()
    conn.close()


def get_stock_counts() -> dict[str, int]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT country_key, COUNT(*) FROM numbers WHERE is_used = 0 GROUP BY country_key"
    )
    rows = cur.fetchall()
    conn.close()
    counts = {k: 0 for k in COUNTRIES}
    for k, cnt in rows:
        counts[k] = cnt
    return counts


def get_active_count(user_id: int) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) FROM numbers WHERE assigned_to = ? AND is_used = 1",
        (user_id,),
    )
    cnt = cur.fetchone()[0]
    conn.close()
    return cnt


def claim_numbers(user_id: int, country_key: str, limit: int) -> list[str]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, phone_number FROM numbers
        WHERE country_key = ? AND is_used = 0
        ORDER BY id ASC LIMIT ?
        """,
        (country_key, limit),
    )
    rows = cur.fetchall()
    claimed = []
    for num_id, phone in rows:
        cur.execute(
            "UPDATE numbers SET is_used = 1, assigned_to = ? WHERE id = ?",
            (user_id, num_id),
        )
        claimed.append(phone)
    conn.commit()
    conn.close()
    return claimed


def add_numbers_db(country_key: str, raw_list: list[str]) -> int:
    added = 0
    conn = get_conn()
    cur = conn.cursor()
    for item in raw_list:
        phone = re.sub(r"[^\d+]", "", item).strip()
        if not phone:
            continue
        try:
            cur.execute(
                "INSERT INTO numbers (country_key, phone_number) VALUES (?, ?)",
                (country_key, phone),
            )
            added += 1
        except sqlite3.IntegrityError:
            pass
    conn.commit()
    conn.close()
    return added


def main_menu_keyboard():
    keyboard = [
        ["📱 Get Numbers", "🌍 Change Country"],
        ["📊 My Stats", "💸 Withdraw"],
        ["🏆 Leaderboard", "🎁 My Referral Link"],
        ["ℹ️ Help"],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def country_list_keyboard():
    stocks = get_stock_counts()

    def label(key):
        return f"{COUNTRIES[key]['name']} ({stocks.get(key, 0)})"

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(label("senegal"), callback_data="country_senegal"),
                InlineKeyboardButton(label("sl"), callback_data="country_sl"),
            ],
            [
                InlineKeyboardButton(label("somalia"), callback_data="country_somalia"),
                InlineKeyboardButton(label("srilanka"), callback_data="country_srilanka"),
            ],
            [
                InlineKeyboardButton(label("uzbek"), callback_data="country_uzbek"),
                InlineKeyboardButton(label("libya"), callback_data="country_libya"),
            ],
            [InlineKeyboardButton("⬅️ Back", callback_data="back_main")],
        ]
    )


def after_number_keyboard():
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🌍 Change Country", callback_data="open_countries"),
                InlineKeyboardButton("📢 OTP Group", url=OTP_GROUP_URL),
            ]
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    referrer_id = None
    if context.args:
        try:
            referrer_id = int(context.args[0])
        except ValueError:
            referrer_id = None

    ensure_user(user_id, referrer_id=referrer_id)
    await update.message.reply_text(
        "👋 স্বাগতম! নিচের মেনু থেকে আপনার প্রয়োজনীয় অপশনটি বেছে নিন:",
        reply_markup=main_menu_keyboard(),
    )


async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (update.message.text or "").strip()
    u_data = get_user(user.id)

    # অ্যাডমিন যদি 'add <country> <numbers>' লিখে পাঠান
    if user.id == ADMIN_ID and text.lower().startswith("add "):
        parts = [p for p in re.split(r"[\s,]+", text[4:].strip()) if p]
        keys_str = ", ".join(COUNTRIES.keys())
        if len(parts) < 2:
            await update.message.reply_text(
                f"লিখুন: `add <country_key> <number1, number2>`\nKeys: `{keys_str}`",
                parse_mode="Markdown",
            )
            return

        c_key = parts[0].lower()
        if c_key not in COUNTRIES:
            await update.message.reply_text(
                f"⚠️ দেশের key সঠিক নয়। Keys: `{keys_str}`",
                parse_mode="Markdown",
            )
            return

        added = add_numbers_db(c_key, parts[1:])
        stocks = get_stock_counts()
        await update.message.reply_text(
            f"✅ {COUNTRIES[c_key]['name']} এ {added} টি নাম্বার যুক্ত হয়েছে। স্টক: {stocks[c_key]}"
        )
        return

    if text == "🌍 Change Country":
        await update.message.reply_text(
            "🌐 একটি দেশ নির্বাচন করুন:", reply_markup=country_list_keyboard()
        )

    elif text == "📱 Get Numbers":
        c_key = u_data["selected_country"]
        c_info = COUNTRIES[c_key]
        nums = claim_numbers(user.id, c_key, NUMBERS_PER_REQUEST)

        if not nums:
            await update.message.reply_text(
                f"⚠️ দুঃখিত, {c_info['name']} দেশে বর্তমানে কোনো নাম্বার স্টকে নেই। অন্য দেশ চেষ্টা করুন।",
                reply_markup=country_list_keyboard(),
            )
            return

        active_cnt = get_active_count(user.id)
        num_lines = "\n".join(f"`{n}`" for n in nums)
        msg = (
            f"🎉 Success! You got {len(nums)} {c_info['name']} new numbers!\n"
            f"🌐 Country Code: {c_info['code']}\n\n"
            f"📱 Without Country Code:\n"
            f"{num_lines}\n\n"
            f"📊 Active Numbers: {active_cnt}"
        )
        await update.message.reply_text(
            msg, parse_mode="Markdown", reply_markup=after_number_keyboard()
        )

    elif text == "📊 My Stats":
        await update.message.reply_text(
            f"📊 আপনার পরিসংখ্যান:\n"
            f"• মোট OTP: {u_data['otp_count']}\n"
            f"• মোট রেফারেল: {u_data['referrals']}\n"
            f"• বর্তমান ব্যালেন্স: {u_data['balance']:.2f} টাকা"
        )

    elif text == "💸 Withdraw":
        if u_data["balance"] <= 0:
            await update.message.reply_text(
                f"💸 আপনার বর্তমান ব্যালেন্স {u_data['balance']:.2f} টাকা। উত্তোলনের জন্য ন্যূনতম ব্যালেন্স প্রয়োজন।"
            )
            return

        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"🔔 নতুন Withdraw রিকোয়েস্ট!\n"
                    f"• ইউজার: {user.full_name} ({user.id})\n"
                    f"• পরিমাণ: {u_data['balance']:.2f} টাকা"
                ),
            )
        except Exception:
            pass

        await update.message.reply_text(
            f"✅ {u_data['balance']:.2f} টাকা উত্তোলনের অনুরোধ অ্যাডমিনের কাছে পাঠানো হয়েছে।"
        )

    elif text == "🏆 Leaderboard":
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 10")
        top_users = cur.fetchall()
        conn.close()

        if not top_users:
            await update.message.reply_text("🏆 শীর্ষ ব্যবহারকারীদের তালিকা এখানে দেখাবে।")
            return

        lines = ["🏆 শীর্ষ ব্যবহারকারীদের তালিকা:\n"]
        for idx, (uid, bal) in enumerate(top_users, start=1):
            lines.append(f"{idx}. ইউজার {uid} — {bal:.2f} টাকা")
        await update.message.reply_text("\n".join(lines))

    elif text == "🎁 My Referral Link":
        user_id = update.effective_user.id
        bot_username = (await context.bot.get_me()).username
        await update.message.reply_text(
            f"🎁 আপনার রেফারেল লিংক:\nhttps://t.me/{bot_username}?start={user_id}"
        )

    elif text == "ℹ️ Help":
        await update.message.reply_text(
            "ℹ️ যেকোনো সহায়তার জন্য অ্যাডমিনের সাথে যোগাযোগ করুন।\n"
            "• প্রতি OTP-তে পাবেন ০.৮০ টাকা (৮০ পয়সা)।"
        )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data == "open_countries":
        await query.message.reply_text(
            "🌐 একটি দেশ নির্বাচন করুন:", reply_markup=country_list_keyboard()
        )
    elif query.data == "back_main":
        await query.message.delete()
    elif query.data.startswith("country_"):
        country_key = query.data.replace("country_", "")
        if country_key in COUNTRIES:
            set_user_country(user_id, country_key)
            await query.edit_message_text(
                f"✅ আপনি {COUNTRIES[country_key]['name']} নির্বাচন করেছেন। এখন '📱 Get Numbers' বাটনে চাপুন।"
            )


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    doc = update.message.document
    if not doc or not doc.file_name.endswith(".txt"):
        await update.message.reply_text("⚠️ অনুগ্রহ করে শুধু .txt ফাইল পাঠান।")
        return

    country_key = (update.message.caption or "libya").strip().lower()
    if country_key not in COUNTRIES:
        country_key = "libya"

    tg_file = await doc.get_file()
    raw_bytes = await tg_file.download_as_bytearray()
    lines = [
        ln.strip()
        for ln in raw_bytes.decode("utf-8", errors="ignore").splitlines()
        if ln.strip()
    ]

    added = add_numbers_db(country_key, lines)
    stocks = get_stock_counts()
    await update.message.reply_text(
        f"✅ {COUNTRIES[country_key]['name']} এর জন্য {added} টি নতুন নাম্বার যুক্ত হয়েছে! স্টক: {stocks[country_key]}"
    )


async def monitor_otp_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg or msg.chat.id != OTP_GROUP_ID or not msg.text:
        return

    found_nums = re.findall(r"\d{7,15}", msg.text)
    found_otps = re.findall(r"\b\d{4,8}\b", msg.text)
    if not found_nums:
        return

    conn = get_conn()
    cur = conn.cursor()

    for raw_num in found_nums:
        suffix = raw_num[-7:]
        cur.execute(
            "SELECT assigned_to FROM numbers WHERE phone_number LIKE ? AND is_used = 1",
            (f"%{suffix}",),
        )
        row = cur.fetchone()
        if row and row[0]:
            user_id = row[0]
            cur.execute(
                "UPDATE users SET balance = balance + ?, otp_count = otp_count + 1 WHERE user_id = ?",
                (OTP_REWARD, user_id),
            )
            conn.commit()

            otp_code = found_otps[-1] if found_otps else "প্রাপ্ত হয়েছে"
            try:
                await context.bot.send_message(
                    chat_id=user_id,
                    text=(
                        f"📩 নতুন OTP পাওয়া গেছে!\n"
                        f"📱 নাম্বার: {raw_num}\n"
                        f"🔐 কোড: {otp_code}\n"
                        f"💰 যুক্ত হয়েছে: +{OTP_REWARD:.2f} টাকা (৮০ পয়সা)"
                    ),
                )
            except Exception:
                pass
            break

    conn.close()


def main():
    if not BOT_TOKEN:
        print("Error: BOT_TOKEN খালি আছে! কোডের শুরুতে আপনার টোকেন বসান।")
        return

    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(
        MessageHandler(filters.Chat(chat_id=OTP_GROUP_ID) & filters.TEXT, monitor_otp_group)
    )
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu))
    app.add_handler(CallbackQueryHandler(button_callback))

    print("বট চালু হয়েছে...")
    app.run_polling()


if __name__ == "__main__":
    main()
