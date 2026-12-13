import sqlite3, json
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

# ================= SETTINGS =================
BOT_TOKEN = "9060085396:AAFgI7qm9IXAU2dqmIyZ79vD6UWyhluyzTI"
BOT_NAME = "SvXRfr Bot"
ADMIN_ID = 7996260382
VERIFY_URL = "https://shivxpreet.github.io/Verify-page/"

REWARDS = {
    "Amazon": {"name": "Amazon Pay ₹20", "cost": 5},
    "Redeem": {"name": "Redeem Code ₹10", "cost": 3},
    "Meesho": {"name": "Meesho Voucher", "cost": 3},
}
# ============================================

# Database setup (WAL mode for fast reading/writing)
conn = sqlite3.connect("svxrfr.db", check_same_thread=False)
conn.execute('PRAGMA journal_mode=WAL;') 
cur = conn.cursor()

cur.execute("""CREATE TABLE IF NOT EXISTS users(
 user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
 points INTEGER DEFAULT 0, referred_by INTEGER,
 is_verified INTEGER DEFAULT 0, is_banned INTEGER DEFAULT 0,
 device_ip TEXT, joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
cur.execute("""CREATE TABLE IF NOT EXISTS stock(
 id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT,
 code TEXT UNIQUE, added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
cur.execute("""CREATE TABLE IF NOT EXISTS redeems(
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, category TEXT,
 code TEXT, points_spent INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
cur.execute("""CREATE TABLE IF NOT EXISTS settings(
 key TEXT PRIMARY KEY, value TEXT)""")
conn.commit()

try:
    cur.execute("ALTER TABLE users ADD COLUMN device_ip TEXT")
    conn.commit()
except: pass

def get_user(uid):
    cur.execute("SELECT * FROM users WHERE user_id=?", (uid,)); return cur.fetchone()

def add_user(uid, un, fn, ref=None):
    cur.execute("INSERT OR IGNORE INTO users(user_id,username,first_name,referred_by) VALUES(?,?,?,?)",
                (uid, un, fn, ref)); conn.commit()

def add_points(uid, p):
    cur.execute("UPDATE users SET points=points+? WHERE user_id=?", (p, uid)); conn.commit()

def is_admin(uid): return uid == ADMIN_ID

def get_force_channel():
    cur.execute("SELECT value FROM settings WHERE key='force_channel'")
    row = cur.fetchone()
    return row[0] if row else None

def main_kb():
    return ReplyKeyboardMarkup([
        [KeyboardButton("🔗 My Referral Link"), KeyboardButton("👤 My Profile")],
        [KeyboardButton("🏆 Leaderboard"), KeyboardButton("🎁 Redeem")],
        [KeyboardButton("🏔 Hike Claim"), KeyboardButton("📜 Terms")],
    ], resize_keyboard=True)

def admin_kb():
    return ReplyKeyboardMarkup([
        [KeyboardButton("📦 Add Stock"), KeyboardButton("🗑 Unadd Stock")],
        [KeyboardButton("👥 Users"), KeyboardButton("🔗 Refers")],
        [KeyboardButton("🚫 Ban"), KeyboardButton("✅ Unban")],
        [KeyboardButton("✔ Verify User"), KeyboardButton("📊 Stats")],
        [KeyboardButton("➕ Give Points"), KeyboardButton("📢 Broadcast")],
        [KeyboardButton("📢 Add Channel"), KeyboardButton("⬅ Back")],
    ], resize_keyboard=True)

def cat_kb(prefix):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Amazon", callback_data=f"{prefix}_Amazon")],
        [InlineKeyboardButton("Redeem", callback_data=f"{prefix}_Redeem")],
        [InlineKeyboardButton("Meesho", callback_data=f"{prefix}_Meesho")],
    ])

async def is_joined(user_id, context):
    channel = get_force_channel()
    if not channel:
        return True
    try:
        member = await context.bot.get_chat_member(chat_id=channel, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return True 

# ---------------- START ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    ex = get_user(u.id)
    ref = None
    if context.args and not ex:
        try:
            ref = int(context.args[0])
            if ref == u.id: ref = None
        except: ref = None
    
    add_user(u.id, u.username, u.first_name, ref)
    
    if ref and ref != u.id and get_user(ref):
        add_points(ref, 1)
        
    me = get_user(u.id)
    
    if me[6]:
        await update.message.reply_text("🚫 You are banned.")
        return

    channel = get_force_channel()
    if channel:
        joined = await is_joined(u.id, context)
        if not joined:
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/{channel.replace('@','')}")],
                [InlineKeyboardButton("✅ Check Again", callback_data="check_join")]
            ])
            await update.message.reply_text(
                f"⚠️ *Pehle channel join karna zaroori hai!*\n\n"
                f"Bot use karne ke liye neeche diye gaye channel ko join karein.",
                parse_mode="Markdown", reply_markup=kb
            )
            return

    if not me[5]:
        kb = [[KeyboardButton("🔐 Verify Your Device", web_app=WebAppInfo(url=VERIFY_URL))]]
        await update.message.reply_text(
            f"👋 *Welcome to {BOT_NAME}!*\n\n"
            f"⚠️ *Redeem karne ke liye pehle apna device verify karna zaroori hai.*\n\n"
            f"🆔 Your ID: `{u.id}`\n"
            f"ℹ️ Ek device se sirf ek account verify ho sakta hai.\n\n"
            f"👇 Neeche button dabao:",
            parse_mode="Markdown", 
            reply_markup=ReplyKeyboardMarkup(kb, resize_keyboard=True)
        )
        return

    await update.message.reply_text(
        f"👋 *Welcome back to {BOT_NAME}!*\n\n"
        f"🆔 ID: `{u.id}`\n💎 Points: *{me[3]}*\n"
        f"✅ Verified: Yes\n\n👇 Buttons use karo",
        parse_mode="Markdown", reply_markup=main_kb()
    )

async def check_join_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    joined = await is_joined(q.from_user.id, context)
    if joined:
        await q.message.delete()
        await start(update, context)
    else:
        await q.answer("❌ Abhi bhi join nahi kiya hai. Pehle join karo!", show_alert=True)

# ---------------- USER BUTTONS ----------------
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text
    u = update.effective_user
    me = get_user(u.id)
    
    if not me:
        add_user(u.id, u.username, u.first_name)
        me = get_user(u.id)
        
    if me and me[6]:
        await update.message.reply_text("🚫 Banned.")
        return

    if not me[5]:
        await update.message.reply_text("⚠️ Pehle apna device verify karo. /start dabao.")
        return

    if t == "🔗 My Referral Link":
        link = f"https://t.me/{context.bot.username}?start={u.id}"
        await update.message.reply_text(
            f"🔗 *Your Referral Link:*\n\n`{link}`\n\n1 successful refer = *1 point*",
            parse_mode="Markdown")

    elif t == "👤 My Profile":
        ip_display = me[8] if len(me) > 8 and me[8] else 'None'
        joined_display = me[9] if len(me) > 9 else 'N/A'
        await update.message.reply_text(
            f"👤 *Profile*\n\nName: {me[2]}\nID: `{me[0]}`\n💎 Points: *{me[3]}*\n"
            f"✅ Verified: {'Yes' if me[5] else 'No'}\n"
            f"🌐 IP: `{ip_display}`\n📅 Joined: {joined_display}",
            parse_mode="Markdown")

    elif t == "🏆 Leaderboard":
        cur.execute("SELECT first_name,points FROM users WHERE is_verified=1 ORDER BY points DESC LIMIT 10")
        out = "🏆 *Top 10 Referrers*\n\n"
        for i, (n, p) in enumerate(cur.fetchall(), 1):
            out += f"{i}. {n or 'User'} — {p} pts\n"
        await update.message.reply_text(out, parse_mode="Markdown")

    elif t == "📜 Terms":
        await update.message.reply_text(
            "📜 *Terms & Conditions*\n\n"
            "1. Self-referral banned.\n"
            "2. Ek device = ek account. Multiple accounts pe ban.\n"
            "3. Fake accounts pe ban.\n"
            "4. 1 refer = 1 point.\n"
            "5. Amazon Pay ₹20 = 5 pts, Redeem Code ₹10 = 3 pts, Meesho = 3 pts.\n"
            "6. Admin decision final.",
            parse_mode="Markdown")

    elif t == "🎁 Redeem":
        rows = []
        for cat, info in REWARDS.items():
            cur.execute("SELECT COUNT(*) FROM stock WHERE category=?", (cat,))
            avail = cur.fetchone()[0]
            rows.append([InlineKeyboardButton(
                f"{info['name']} — {info['cost']} pts ({avail} left)",
                callback_data=f"rdm_{cat}")])
        await update.message.reply_text("🎁 *Reward chuno:*", parse_mode="Markdown",
                                        reply_markup=InlineKeyboardMarkup(rows))

    elif t == "🏔 Hike Claim":
        cur.execute("SELECT COUNT(*) FROM users WHERE referred_by=?", (u.id,))
        refers = cur.fetchone()[0]
        
        if refers < 5:
            await update.message.reply_text(
                f"❌ *Hike Claim ke liye kam se kam 5 refer chahiye!*\n\n"
                f"Tumhare paas abhi sirf *{refers}* refer hain.",
                parse_mode="Markdown"
            )
            return
            
        context.user_data["pending_hike"] = True
        await update.message.reply_text(
            "🏔 *Hike Claim*\n\n"
            "Apna Hike referral link bhejo.\n"
            "Admin isko verify karke tumhe reward dega.",
            parse_mode="Markdown"
        )

async def handle_hike_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("pending_hike"):
        return 
        
    u = update.effective_user
    link = update.message.text
    
    try:
        await context.bot.send_message(
            ADMIN_ID,
            f"🏔 *New Hike Claim Request*\n\n"
            f"👤 User: {u.first_name}\n"
            f"🆔 ID: `{u.id}`\n"
            f"🔗 Link/Details:\n`{link}`",
            parse_mode="Markdown"
        )
        
        await update.message.reply_text(
            "✅ *Link Admin ko bhej diya gaya hai!*",
            parse_mode="Markdown"
        )
    except Exception:
        await update.message.reply_text("❌ Error aaya. Thodi der baad try karo.")
        
    context.user_data["pending_hike"] = None

# ---------------- REDEEM ----------------
async def redeem_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    cat = q.data.split("_", 1)[1]
    u = q.from_user; me = get_user(u.id)
    info = REWARDS.get(cat)
    
    if not info: return
    if not me or not me[5]:
        await q.edit_message_text("❌ Pehle *Verify* karo!", parse_mode="Markdown"); return
    
    cost = info["cost"]
    if me[3] < cost:
        await q.edit_message_text(f"❌ Kam points. Chahiye {cost}, tumhare {me[3]}"); return
        
    cur.execute("SELECT id,code FROM stock WHERE category=? LIMIT 1", (cat,))
    row = cur.fetchone()
    if not row:
        await q.edit_message_text(f"😕 {info['name']} stock out."); return
        
    sid, code = row
    cur.execute("DELETE FROM stock WHERE id=?", (sid,))
    cur.execute("INSERT INTO redeems(user_id,category,code,points_spent) VALUES(?,?,?,?)",
                (u.id, cat, code, cost))
    add_points(u.id, -cost); conn.commit()
    
    await q.edit_message_text(
        f"✅ *Redeemed!*\n\n🎁 {info['name']}\n🔑 Code: `{code}`\n\n−{cost} pts",
        parse_mode="Markdown")

# ---------------- WEB APP (VERIFY) ----------------
async def webapp_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    me = get_user(u.id)
    
    if not me:
        add_user(u.id, u.username, u.first_name)
        me = get_user(u.id)
        
    if me[6] or me[5]: return
        
    try:
        data = json.loads(update.message.web_app_data.data)
        ip = data.get("ip")
        if not ip: return
    except: return

    cur.execute("SELECT user_id, first_name FROM users WHERE device_ip=?", (ip,))
    existing = cur.fetchone()
    
    if existing and existing[0] != u.id:
        await update.message.reply_text("🚫 Ye device pehle verify ho chuka hai.", parse_mode="Markdown")
        return

    cur.execute("UPDATE users SET is_verified=1, device_ip=? WHERE user_id=?", (ip, u.id))
    conn.commit()
    
    await update.message.reply_text("✅ Verified!", reply_markup=main_kb())
    try: await context.bot.send_message(ADMIN_ID, f"✅ Verified: {u.first_name} (`{u.id}`)", parse_mode="Markdown")
    except: pass

# ---------------- ADMIN PANEL ----------------
async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    await update.message.reply_text("🛠 *Admin Panel*", parse_mode="Markdown", reply_markup=admin_kb())

async def admin_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    t = update.message.text

    if t == "⬅ Back": await update.message.reply_text("Main menu", reply_markup=main_kb())
    elif t == "📊 Stats":
        cur.execute("SELECT COUNT(*) FROM users"); tu = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM users WHERE is_verified=1"); tv = cur.fetchone()[0]
        stock_info = ""
        for cat in REWARDS:
            cur.execute("SELECT COUNT(*) FROM stock WHERE category=?", (cat,)); c = cur.fetchone()[0]
            stock_info += f"📦 {cat}: {c}\n"
        await update.message.reply_text(f"📊 *Stats*\n👥 Users: {tu}\n✅ Verified: {tv}\n\n{stock_info}", parse_mode="Markdown")
    elif t == "👥 Users":
        cur.execute("SELECT user_id,first_name,points,is_verified FROM users ORDER BY joined_at DESC LIMIT 20")
        out = "👥 *Users*\n\n"
        for r in cur.fetchall(): out += f"`{r[0]}` {r[1] or ''} — {r[2]}p\n"
        await update.message.reply_text(out, parse_mode="Markdown")
    elif t == "🔗 Refers":
        cur.execute("SELECT referred_by,COUNT(*) FROM users WHERE referred_by IS NOT NULL GROUP BY referred_by ORDER BY COUNT(*) DESC LIMIT 20")
        out = "🔗 *Top Referrers*\n\n"
        for rid, c in cur.fetchall():
            u = get_user(rid); out += f"`{rid}` {u[2] if u else '?'} — {c} refers\n"
        await update.message.reply_text(out, parse_mode="Markdown")
    elif t in ("📦 Add Stock", "🗑 Unadd Stock", "🚫 Ban", "✅ Unban", "✔ Verify User", "➕ Give Points", "📢 Broadcast", "📢 Add Channel"):
        context.user_data["pending"] = t
        if t == "📦 Add Stock": await update.message.reply_text("📦 *Category:*", parse_mode="Markdown", reply_markup=cat_kb("addcat"))
        elif t == "🗑 Unadd Stock": await update.message.reply_text("🗑 *Category:*", parse_mode="Markdown", reply_markup=cat_kb("delcat"))
        else: await update.message.reply_text(f"{t}\nFormat bhejo:", parse_mode="Markdown")

async def cat_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    prefix, cat = q.data.split("_", 1)
    context.user_data["stock_cat"] = cat
    await q.edit_message_text(f"{cat} — details bhejo:", parse_mode="Markdown")

async def admin_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    action = context.user_data.get("pending")
    if not action: return
    text = update.message.text.strip()

    if action == "📦 Add Stock":
        cat = context.user_data.get("stock_cat"); codes = []
        try:
            if text.startswith("["): codes = json.loads(text)
            else: codes = [text]
        except: return
        added = 0; dup = 0
        for c in codes:
            try: cur.execute("INSERT INTO stock(category,code) VALUES(?,?)", (cat, str(c).strip())); added += 1
            except: dup += 1
        conn.commit()
        await update.message.reply_text(f"✅ {added} added, {dup} skipped")
    elif action == "🗑 Unadd Stock":
        cat = context.user_data.get("stock_cat")
        cur.execute("DELETE FROM stock WHERE category=? AND code=?", (cat, text)); conn.commit()
        await update.message.reply_text("🗑 Removed")
    elif action == "➕ Give Points":
        uid, pts = [x.strip() for x in text.split("|", 1)]
        cur.execute("UPDATE users SET points=points+? WHERE user_id=?", (int(pts), int(uid))); conn.commit()
        await update.message.reply_text("✅ Points added")
    elif action == "📢 Broadcast":
        cur.execute("SELECT user_id FROM users"); users = cur.fetchall()
        for (uid,) in users:
            try: await context.bot.send_message(uid, f"📢 *Announcement*\n\n{text}", parse_mode="Markdown")
            except: pass
        await update.message.reply_text("✅ Broadcast done")
    
    # YAHAN FIX KIYA GAYA HAI (Button ka naam match kiya hai)
    elif action == "📢 Add Channel":
        if not text.startswith("@"): text = "@" + text
        cur.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('force_channel', ?)", (text,)); conn.commit()
        await update.message.reply_text(f"✅ Channel set: {text}")
        
    else:
        try:
            uid = int(text)
            col = {"🚫 Ban":"is_banned=1", "✅ Unban":"is_banned=0", "✔ Verify User":"is_verified=1"}[action]
            cur.execute(f"UPDATE users SET {col} WHERE user_id=?", (uid,)); conn.commit()
            await update.message.reply_text("✅ Done")
        except: pass
    context.user_data["pending"] = None; context.user_data.pop("stock_cat", None)

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CallbackQueryHandler(redeem_cb, pattern="^rdm_"))
    app.add_handler(CallbackQueryHandler(check_join_cb, pattern="^check_join$"))
    app.add_handler(CallbackQueryHandler(cat_cb, pattern="^(addcat|delcat)_"))
    app.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, webapp_data))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Regex("^(📦 Add Stock|🗑 Unadd Stock|🚫 Ban|✅ Unban|✔ Verify User|➕ Give Points|📢 Broadcast|📢 Add Channel)$"), admin_buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Regex("^(⬅ Back|📊 Stats|👥 Users|🔗 Refers)$"), admin_buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_hike_link), group=0)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_input), group=1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, buttons), group=2)
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
