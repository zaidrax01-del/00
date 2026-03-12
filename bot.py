import sqlite3
import random
from datetime import datetime, timedelta

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ChatPermissions
)

from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

TOKEN = "YOUR_BOT_TOKEN"

# ---------------- DATABASE ----------------

db = sqlite3.connect("bot.db", check_same_thread=False)
cursor = db.cursor()

cursor.execute(
"CREATE TABLE IF NOT EXISTS users(chat_id INTEGER,user_id INTEGER,username TEXT)"
)

cursor.execute(
"CREATE TABLE IF NOT EXISTS filters(chat_id INTEGER,word TEXT,reply TEXT)"
)

cursor.execute(
"CREATE TABLE IF NOT EXISTS welcome(chat_id INTEGER PRIMARY KEY,text TEXT,image TEXT)"
)

db.commit()

captcha = {}

# ---------------- HELP ----------------

HELP_TEXT = """
🛡 MODERATION

/ban [reply/@username/userid]
Ban a user

/unban [userid]
Unban user

/mute [reply] [minutes]
Mute user

/unmute [reply]
Unmute user


🎉 WELCOME

/setwelcome <text>
Set welcome message

/setwelcomeimage
Reply to an image with this command


🚫 FILTERS

/filter <word> <reply>
Create filter

/removefilter <word>
Remove filter

/delfilters
Delete all filters


👥 TAGGING

/tagall
Mention all members


⚙ CONFIGURE

Press Configure button in group


🛡 CAPTCHA

Automatic verification when new users join
"""

# ---------------- START ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if update.effective_chat.type == "private":

        keyboard = [
            [InlineKeyboardButton(
                "Add Bot To Group",
                url=f"https://t.me/{context.bot.username}?startgroup=true"
            )],
            [InlineKeyboardButton("Help", callback_data="help")]
        ]

    else:

        keyboard = [
            [InlineKeyboardButton("Configure", callback_data="config")],
            [InlineKeyboardButton("Help", callback_data="help")]
        ]

    await update.message.reply_text(
        "Bot is active.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ---------------- HELP BUTTON ----------------

async def help_button(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    await query.message.reply_text(HELP_TEXT)

# ---------------- STORE USERS ----------------

async def store_user(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user = update.effective_user
    chat = update.effective_chat

    cursor.execute(
        "INSERT INTO users VALUES(?,?,?)",
        (chat.id,user.id,user.username)
    )

    db.commit()

# ---------------- TAGALL ----------------

async def tagall(update: Update, context: ContextTypes.DEFAULT_TYPE):

    chat = update.effective_chat.id

    cursor.execute(
        "SELECT DISTINCT user_id FROM users WHERE chat_id=?",
        (chat,)
    )

    members = cursor.fetchall()

    text = ""

    for m in members:
        text += f"[user](tg://user?id={m[0]}) "

    await update.message.reply_text(
        text,
        parse_mode="Markdown"
    )

# ---------------- BAN ----------------

async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if update.message.reply_to_message:

        user = update.message.reply_to_message.from_user.id

        await context.bot.ban_chat_member(
            update.effective_chat.id,
            user
        )

        await update.message.reply_text("User banned")

# ---------------- UNBAN ----------------

async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if context.args:

        uid = int(context.args[0])

        await context.bot.unban_chat_member(
            update.effective_chat.id,
            uid
        )

        await update.message.reply_text("User unbanned")

# ---------------- MUTE ----------------

async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if update.message.reply_to_message:

        uid = update.message.reply_to_message.from_user.id
        minutes = 10

        if context.args:
            minutes = int(context.args[0])

        until = datetime.utcnow() + timedelta(minutes=minutes)

        await context.bot.restrict_chat_member(
            update.effective_chat.id,
            uid,
            ChatPermissions(can_send_messages=False),
            until_date=until
        )

        await update.message.reply_text("User muted")

# ---------------- UNMUTE ----------------

async def unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if update.message.reply_to_message:

        uid = update.message.reply_to_message.from_user.id

        await context.bot.restrict_chat_member(
            update.effective_chat.id,
            uid,
            ChatPermissions(can_send_messages=True)
        )

        await update.message.reply_text("User unmuted")

# ---------------- FILTER ADD ----------------

async def filter_add(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if len(context.args) < 2:
        return

    chat = update.effective_chat.id

    word = context.args[0]
    reply = " ".join(context.args[1:])

    cursor.execute(
        "INSERT INTO filters VALUES(?,?,?)",
        (chat,word,reply)
    )

    db.commit()

    await update.message.reply_text("Filter added")

# ---------------- FILTER CHECK ----------------

async def filter_check(update: Update, context: ContextTypes.DEFAULT_TYPE):

    chat = update.effective_chat.id
    text = update.message.text.lower()

    cursor.execute(
        "SELECT word,reply FROM filters WHERE chat_id=?",
        (chat,)
    )

    rows = cursor.fetchall()

    for word,reply in rows:

        if word in text:

            await update.message.reply_text(reply)

# ---------------- WELCOME ----------------

async def set_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):

    text = " ".join(context.args)

    cursor.execute(
        "INSERT OR REPLACE INTO welcome(chat_id,text) VALUES (?,?)",
        (update.effective_chat.id,text)
    )

    db.commit()

    await update.message.reply_text("Welcome saved")

# ---------------- NEW MEMBER + CAPTCHA ----------------

async def new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):

    chat = update.effective_chat.id

    for user in update.message.new_chat_members:

        a = random.randint(1,9)
        b = random.randint(1,9)

        answer = a + b

        captcha[user.id] = answer

        buttons = [
            [
                InlineKeyboardButton(str(answer),callback_data=f"cap_{user.id}_{answer}"),
                InlineKeyboardButton(str(answer+1),callback_data=f"cap_{user.id}_{answer+1}"),
                InlineKeyboardButton(str(answer-1),callback_data=f"cap_{user.id}_{answer-1}"),
                InlineKeyboardButton(str(answer+2),callback_data=f"cap_{user.id}_{answer+2}")
            ]
        ]

        await context.bot.restrict_chat_member(
            chat,
            user.id,
            ChatPermissions(can_send_messages=False)
        )

        await context.bot.send_message(
            chat,
            f"{user.first_name} solve {a}+{b}",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

# ---------------- CAPTCHA BUTTON ----------------

async def captcha_button(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    data = query.data.split("_")

    uid = int(data[1])
    ans = int(data[2])

    if captcha.get(uid) == ans:

        await context.bot.restrict_chat_member(
            query.message.chat.id,
            uid,
            ChatPermissions(can_send_messages=True)
        )

        await query.message.reply_text("Verified")

# ---------------- CONFIG PANEL ----------------

async def configure(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("Welcome",callback_data="w")],
        [InlineKeyboardButton("Filters",callback_data="f")],
        [InlineKeyboardButton("Protection",callback_data="p")],
        [InlineKeyboardButton("Back",callback_data="back")]
    ]

    await query.edit_message_text(
        "Configure panel",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ---------------- MAIN ----------------

def main():

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("ban",ban))
    app.add_handler(CommandHandler("unban",unban))
    app.add_handler(CommandHandler("mute",mute))
    app.add_handler(CommandHandler("unmute",unmute))
    app.add_handler(CommandHandler("tagall",tagall))

    app.add_handler(CommandHandler("filter",filter_add))
    app.add_handler(CommandHandler("setwelcome",set_welcome))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,filter_check))
    app.add_handler(MessageHandler(filters.ALL,store_user))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS,new_member))

    app.add_handler(CallbackQueryHandler(help_button,pattern="help"))
    app.add_handler(CallbackQueryHandler(configure,pattern="config"))
    app.add_handler(CallbackQueryHandler(captcha_button,pattern="cap_"))

    print("Bot running...")

    app.run_polling()

if __name__ == "__main__":
    main()