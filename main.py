
import os
import logging
from collections import defaultdict

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from openai import AsyncOpenAI

# Configuration
BOT_TOKEN = os.getenv("BOT_TOKEN")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
MODEL = "deepseek-flash"

if not BOT_TOKEN or not DEEPSEEK_API_KEY:
    raise RuntimeError("Missing BOT_TOKEN or DEEPSEEK_API_KEY")

client = AsyncOpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com",
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("NEXORA_AI")

# Temporary conversation memory per Telegram user
conversations = defaultdict(list)
MAX_HISTORY = 16

SYSTEM_PROMPT = """
أنت NEXORA AI، مساعد ذكي احترافي.
تحدث باللغة العربية افتراضياً.
كن واضحاً ومفيداً ودقيقاً.
ساعد في البرمجة والتقنية والترجمة والكتابة.
إذا لم تعرف الإجابة، وضح ذلك ولا تخترع المعلومات.
"""

def keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🧠 محادثة جديدة", callback_data="new"),
            InlineKeyboardButton("ℹ️ حول البوت", callback_data="about"),
        ],
        [
            InlineKeyboardButton("📊 حالتي", callback_data="status"),
        ],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name or "صديقي"

    await update.message.reply_text(
        f"أهلاً {name} في NEXORA AI 🧠\n\n"
        "أنا مساعدك الذكي المدعوم بـ DeepSeek.\n"
        "أرسل سؤالك لنبدأ المحادثة!",
        reply_markup=keyboard()
    )

async def new_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conversations[user_id] = []

    await update.message.reply_text(
        "تم بدء محادثة جديدة 🧠",
        reply_markup=keyboard()
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    if not user_text or len(user_text) > 12000:
        await update.message.reply_text("الرسالة فارغة أو طويلة جداً.")
        return

    history = conversations[user_id]
    history.append({"role": "user", "content": user_text})

    status = await update.message.reply_text("🧠 NEXORA AI يفكر...")

    try:
        response = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                *history[-MAX_HISTORY:],
            ],
            max_tokens=2000,
        )

        answer = response.choices[0].message.content or "لم أتمكن من إنشاء إجابة."

        history.append({"role": "assistant", "content": answer})
        conversations[user_id] = history[-MAX_HISTORY:]

        # Telegram message limit
        for i in range(0, len(answer), 4000):
            await update.message.reply_text(answer[i:i + 4000])

        await status.delete()

    except Exception:
        logger.exception("AI request failed")
        await status.edit_text(
            "حدث خطأ أثناء الاتصال بالذكاء الاصطناعي. حاول مرة أخرى."
        )

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    if query.data == "new":
        conversations[user_id] = []
        await query.message.reply_text("بدأنا محادثة جديدة 🧠")

    elif query.data == "about":
        await query.message.reply_text(
            "NEXORA AI\n"
            "مساعد ذكي يعمل باستخدام DeepSeek."
        )

    elif query.data == "status":
        count = len(conversations[user_id]) // 2
        await query.message.reply_text(
            f"📊 عدد الرسائل في ذاكرتك الحالية: {count}"
        )

async def error_handler(update, context):
    logger.error("Update error: %s", context.error)

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("new", new_chat))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)

    logger.info("NEXORA AI is running")
    app.run_polling()

if __name__ == "__main__":
    main()
