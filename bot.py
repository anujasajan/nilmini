import os
os.environ["PTB_NO_JOBQUEUE"] = "1"

import logging
from typing import Dict

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.constants import ParseMode
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# CONFIG
BOT_TOKEN = os.getenv("BOT_TOKEN", '8544370329:AAHbD284SzQHPCtwJFcKV3TEmd_pJ0Cip-8')
ADMIN_ID = 7760764235
CHANNEL_ID = -1003330563163
VIDEO_IDS = [2, 3, 4, 5]

AGE_BUTTON_TEXT = "✅ මම දැනටම 18යි"
CONTACT_BUTTON_TEXT = "📱 ක්ලික් කරන්න"

START_TEXT = (
    "💋ප්‍රවේශය ලබා ගැනීමට, ඔබ වයස අවුරුදු 18ට වැඩි බව තහවුරු කරන්න!🔞\n"
    "👉 තහවුරු කිරීමට, පහත බොත්තම ක්ලික් කරන්න!🔞\n"
    "👇 (✅ මම දැනටම 18!) 👇"
)
ASK_CONTACT_TEXT = (
    "ඔබගේ ප්‍රවේශය තහවුරු කිරීමට, \n"
    "පහත බොත්තම ඔබන්න."
)
ENTER_CODE_TEXT = "🔒 අප ඔබට එවූ තහවුරුකිරීමේ කේතය ඇතුලත් කරන්න.   සොයා ගැනීමට නොහැකිනම් මෙම ලින්ක් එක https://t.me/+42777 ක්ලික් කර කේතය ලබාගන්න( එය නිවැරදිව ඇතුලත් කිරීමට වග බලාගන්න) "
CODE_WRONG_TEXT = "කේතය වැරදි නැවත උත්සහ කරන්න"
CODE_WAIT_ADMIN_TEXT = "⏳ ඔබ ඇතුලත් කළ කේතය අනුමත කිරීම සඳහා රැඳී සිටින්න."

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

user_code_buffer: Dict[int, str] = {}
user_code_msg_id: Dict[int, int] = {}


def code_progress_text(code: str) -> str:
    blanks = ["_"] * 5
    for i, d in enumerate(code[:5]):
        blanks[i] = d
    return f"{ENTER_CODE_TEXT}\n\nකේතය: {' '.join(blanks)}"


def build_digit_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(str(i), callback_data=f"digit:{i}") for i in range(1, 4)],
        [InlineKeyboardButton(str(i), callback_data=f"digit:{i}") for i in range(4, 7)],
        [InlineKeyboardButton(str(i), callback_data=f"digit:{i}") for i in range(7, 10)],
        [InlineKeyboardButton("0", callback_data="digit:0")],
    ]
    return InlineKeyboardMarkup(rows)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = ReplyKeyboardMarkup(
        [[KeyboardButton(AGE_BUTTON_TEXT)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await update.effective_chat.send_message(START_TEXT, reply_markup=kb)


async def handle_age_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = ReplyKeyboardMarkup(
        [[KeyboardButton(CONTACT_BUTTON_TEXT, request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await update.effective_chat.send_message(ASK_CONTACT_TEXT, reply_markup=kb)


async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    user = update.effective_user
    contact = msg.contact

    if not contact or contact.user_id != user.id:
        await msg.reply_text(
            "කරුණාකර ඔබගේම දුරකථන අංකය බෙදා ගන්න.",
            reply_markup=ReplyKeyboardMarkup(
                [[KeyboardButton(CONTACT_BUTTON_TEXT, request_contact=True)]],
                resize_keyboard=True,
                one_time_keyboard=True,
            ),
        )
        return

    full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
    username = f"@{user.username}" if user.username else "—"
    phone = contact.phone_number

    admin_text = (
        "🆕 නව පරිශීලක තොරතුරු\n\n"
        f"• Name: {full_name}\n"
        f"• Username: {username}\n"
        f"• User ID: <code>{user.id}</code>\n"
        f"• Phone: <code>{phone}</code>\n\n"
        "⬇️ Approve click කරන්න"
    )

    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=admin_text,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("✅ Approve", callback_data=f"age_ok:{user.id}")]]
            ),
        )
    except Exception as e:
        logger.error(f"Failed to send admin message: {e}")

    await msg.reply_text("⏳ Admin අවසරය සඳහා රැඳී සිටින්න.", reply_markup=ReplyKeyboardRemove())


async def cbquery_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    await query.answer()

    # Age approval
    if data.startswith("age_ok:") and query.from_user.id == ADMIN_ID:
        user_id = int(data.split(":")[1])
        await send_code_keypad(context, user_id)
        await query.edit_message_reply_markup(None)

    # Digit input for code
    elif data.startswith("digit:"):
        digit = data.split(":")[1]
        user_id = update.effective_user.id
        code = user_code_buffer.get(user_id, "")

        if len(code) < 5:
            code += digit
            user_code_buffer[user_id] = code
            msg_id = user_code_msg_id.get(user_id)
            await context.bot.edit_message_text(
                chat_id=user_id,
                message_id=msg_id,
                text=code_progress_text(code),
                reply_markup=build_digit_keyboard(),
            )

        if len(code) == 5:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"🔐 Verify code\n• User ID: <code>{user_id}</code>\n• Code: <b>{code}</b>"
                ),
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton("✅ Approve", callback_data=f"code_ok:{user_id}"),
                            InlineKeyboardButton("❌ Wrong", callback_data=f"code_bad:{user_id}")
                        ]
                    ]
                ),
            )
            msg_id = user_code_msg_id.get(user_id)
            await context.bot.edit_message_text(
                chat_id=user_id,
                message_id=msg_id,
                text=f"{code_progress_text(code)}\n\n{CODE_WAIT_ADMIN_TEXT}",
            )

    # Code approved → send channel videos
    elif data.startswith("code_ok:") and query.from_user.id == ADMIN_ID:
        user_id = int(data.split(":")[1])

        # Send all channel videos
        for vid_msg_id in VIDEO_IDS:
            try:
                await context.bot.copy_message(
                    chat_id=user_id,
                    from_chat_id=CHANNEL_ID,
                    message_id=vid_msg_id
                )
            except Exception as e:
                await context.bot.send_message(ADMIN_ID, f"Failed to send video {vid_msg_id}: {e}")

        await context.bot.send_message(user_id, "✅ තවත් වීඩියො අවශ්‍යනම් අප සමග දිගටම රැදී සිටින්න.!")
        await query.edit_message_reply_markup(None)

    # Code rejected
    elif data.startswith("code_bad:") and query.from_user.id == ADMIN_ID:
        user_id = int(data.split(":")[1])
        await context.bot.send_message(user_id, CODE_WRONG_TEXT)
        await send_code_keypad(context, user_id)
        await query.edit_message_reply_markup(None)


async def send_code_keypad(context, user_id: int):
    user_code_buffer[user_id] = ""
    sent = await context.bot.send_message(
        chat_id=user_id,
        text=code_progress_text(""),
        reply_markup=build_digit_keyboard(),
    )
    user_code_msg_id[user_id] = sent.message_id


def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & filters.Regex(rf"^{AGE_BUTTON_TEXT}$"), handle_age_confirm))
    app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    app.add_handler(CallbackQueryHandler(cbquery_router))

    print("Bot started…")
    app.run_polling()


if __name__ == "__main__":
    main()
