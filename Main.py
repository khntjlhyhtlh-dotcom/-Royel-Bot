import logging
import os
import requests
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
SCRIPTBLOX_SEARCH_URL = "https://scriptblox.com/api/v1/script/search"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; RoyelBot/1.0)"
}


def search_scriptblox(query: str, page: int = 1) -> dict:
    try:
        response = requests.get(
            SCRIPTBLOX_SEARCH_URL,
            params={"q": query, "page": page},
            headers=HEADERS,
            timeout=12,
        )
        response.raise_for_status()
        data = response.json()
        result = data.get("result", {})
        return {
            "scripts": result.get("scripts", []),
            "total_pages": result.get("totalPages", 1),
            "error": None,
        }
    except requests.RequestException as exc:
        logging.error("ScriptBlox API error: %s", exc)
        return {"scripts": [], "total_pages": 1, "error": "تعذر الاتصال بـ ScriptBlox حالياً."}


def format_results_text(query: str, page: int, total_pages: int, scripts: list) -> str:
    if not scripts:
        return f"❌ لم يتم العثور على سكربتات لـ: <b>{query}</b>"

    lines = [f"👑 نتائج البحث عن: <b>{query}</b> (صفحة {page} من {total_pages})\n"]

    for idx, item in enumerate(scripts[:6], start=1):
        title = item.get("title") or "بدون عنوان"
        game_name = (item.get("game") or {}).get("name") or "لعبة غير محددة"
        script_type = item.get("scriptType") or "غير محدد"
        slug = item.get("slug") or ""
        url = f"https://scriptblox.com/script/{slug}" if slug else "https://scriptblox.com"
        verified = "✅" if item.get("verified") else "⚠️"

        lines.append(
            f"{idx}. {verified} <b>{title}</b>\n"
            f"   🎮 اللعبة: {game_name} | 🏷️ {script_type}\n"
            f"   🔗 <a href=\"{url}\">فتح صفحة السكربت</a>"
        )

    return "\n\n".join(lines)


def build_pagination_keyboard(query: str, page: int, total_pages: int) -> InlineKeyboardMarkup | None:
    buttons = []
    if page > 1:
        buttons.append(
            InlineKeyboardButton("⬅️ السابق", callback_data=f"pg|{page - 1}|{query[:45]}")
        )
    if page < total_pages:
        buttons.append(
            InlineKeyboardButton("التالي ➡️", callback_data=f"pg|{page + 1}|{query[:45]}")
        )

    return InlineKeyboardMarkup([buttons]) if buttons else None


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    welcome_text = (
        "أهلاً بك في <b>رويال بوت</b> 👑\n\n"
        "أرسل لي <b>اسم اللعبة أو السكربت</b> (مثل: <code>Split or steal</code>) "
        "وسأبحث لك عنه في <b>ScriptBlox</b> مباشرة."
    )
    await update.message.reply_text(welcome_text, parse_mode="HTML")


async def handle_search_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    query = update.message.text.strip()
    if len(query) < 2:
        await update.message.reply_text("اكتب كلمة بحث أطول قليلاً (حرفين على الأقل).")
        return

    status_msg = await update.message.reply_text(f"⏳ جاري البحث عن <b>{query}</b>...", parse_mode="HTML")

    data = search_scriptblox(query=query, page=1)
    if data["error"]:
        await status_msg.edit_text(f"⚠️ {data['error']}")
        return

    text = format_results_text(
        query=query,
        page=1,
        total_pages=data["total_pages"],
        scripts=data["scripts"],
    )
    keyboard = build_pagination_keyboard(query=query, page=1, total_pages=data["total_pages"])

    await status_msg.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=keyboard,
        disable_web_page_preview=True,
    )


async def handle_pagination_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query_obj = update.callback_query
    if not query_obj or not query_obj.data:
        return

    await query_obj.answer()
    parts = query_obj.data.split("|", maxsplit=2)
    if len(parts) != 3:
        return

    _, page_str, search_query = parts
    page = int(page_str)

    data = search_scriptblox(query=search_query, page=page)
    if data["error"]:
        await query_obj.edit_message_text(f"⚠️ {data['error']}")
        return

    text = format_results_text(
        query=search_query,
        page=page,
        total_pages=data["total_pages"],
        scripts=data["scripts"],
    )
    keyboard = build_pagination_keyboard(
        query=search_query,
        page=page,
        total_pages=data["total_pages"],
    )

    await query_obj.edit_message_text(
        text,
        parse_mode="HTML",
        reply_markup=keyboard,
        disable_web_page_preview=True,
    )


def main() -> None:
    if not BOT_TOKEN:
        raise ValueError("يرجى ضبط متغير البيئة BOT_TOKEN قبل تشغيل البوت.")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CallbackQueryHandler(handle_pagination_callback, pattern=r"^pg\|"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_search_message))

    print("رويال بوت يعمل الآن...")
    app.run_polling()


if __name__ == "__main__":
    main()
  
