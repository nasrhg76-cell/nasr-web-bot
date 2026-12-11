import os
import sqlite3
from urllib.parse import quote_plus
from datetime import datetime, timezone
from contextlib import asynccontextmanager

import httpx
import phonenumbers
from phonenumbers import geocoder, carrier, timezone as phone_tz
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "nasr_secret_98765")
BASE_URL = os.getenv("BASE_URL", "").rstrip("/")
DB_PATH = os.getenv("DB_PATH", "osint_bot.db")

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT,
                phone TEXT,
                country TEXT,
                operator TEXT,
                notes TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                query_type TEXT,
                query_value TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.commit()


def log_query(chat_id: int, q_type: str, q_val: str):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO logs (chat_id, query_type, query_value, created_at) VALUES (?, ?, ?, ?)",
            (chat_id, q_type, q_val, now),
        )
        conn.commit()


def analyze_phone(raw_phone: str) -> dict:
    cleaned = raw_phone.strip()
    if not cleaned.startswith("+"):
        cleaned = "+" + cleaned
    parsed = phonenumbers.parse(cleaned, None)
    is_valid = phonenumbers.is_valid_number(parsed)
    intl_format = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    e164_format = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    country = geocoder.description_for_number(parsed, "ar") or "غير محدد"
    operator = carrier.name_for_number(parsed, "ar") or "غير محدد"
    tz = ", ".join(phone_tz.time_zones_for_number(parsed)) or "غير محدد"
    return {
        "valid": is_valid,
        "intl": intl_format,
        "e164": e164_format,
        "country": country,
        "operator": operator,
        "timezone": tz,
    }


def build_osint_links(query: str) -> str:
    q = quote_plus(f'"{query}"')
    return (
        f"• <a href='https://www.google.com/search?q={q}'>بحث Google المباشر</a>\n"
        f"• <a href='https://duckduckgo.com/?q={q}'>بحث DuckDuckGo</a>\n"
        f"• <a href='https://www.google.com/search?q={quote_plus(query)}+site:linkedin.com'>بحث LinkedIn</a>\n"
        f"• <a href='https://www.google.com/search?q={quote_plus(query)}+site:x.com+OR+site:facebook.com'>بحث المنصات العامة</a>"
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)


async def send_msg(chat_id: int, text: str):
    if not BOT_TOKEN:
        return
    async with httpx.AsyncClient(timeout=10.0) as client:
        await client.post(
            f"{TELEGRAM_API}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
        )


@app.get("/", response_class=HTMLResponse)
async def dashboard(q: str = ""):
    with sqlite3.connect(DB_PATH) as conn:
        rec_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        log_count = conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
        if q.strip():
            kw = f"%{q.strip()}%"
            latest = conn.execute(
                "SELECT full_name, phone, country, operator, created_at FROM records "
                "WHERE full_name LIKE ? OR phone LIKE ? OR notes LIKE ? ORDER BY id DESC LIMIT 25",
                (kw, kw, kw),
            ).fetchall()
        else:
            latest = conn.execute(
                "SELECT full_name, phone, country, operator, created_at FROM records ORDER BY id DESC LIMIT 10"
            ).fetchall()

    rows = "".join(
        f"<tr><td>{r[0] or '-'}</td><td dir='ltr'>{r[1] or '-'}</td><td>{r[2] or '-'}</td><td>{r[3] or '-'}</td><td>{r[4]}</td></tr>"
        for r in latest
    ) or "<tr><td colspan='5'>لا توجد سجلات مطابقة</td></tr>"

    return f"""
    <!DOCTYPE html>
    <html lang="ar" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>واجهة بوت OSINT</title>
        <style>
            body {{ font-family: system-ui, sans-serif; background: #0b1120; color: #e2e8f0; margin: 0; padding: 1.5rem; }}
            .wrap {{ max-width: 840px; margin: auto; }}
            .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin: 1.2rem 0; }}
            .box {{ background: #1e293b; padding: 1rem 1.2rem; border-radius: 10px; border: 1px solid #334155; }}
            .box h2 {{ margin: 0.3rem 0 0; color: #38bdf8; }}
            form {{ display: flex; gap: 0.5rem; margin-bottom: 1.2rem; }}
            input {{ flex: 1; padding: 0.7rem; border-radius: 8px; border: 1px solid #334155; background: #1e293b; color: #fff; }}
            button {{ padding: 0.7rem 1.2rem; border-radius: 8px; border: none; background: #0284c7; color: #fff; cursor: pointer; }}
            table {{ width: 100%; border-collapse: collapse; background: #1e293b; border-radius: 10px; overflow: hidden; }}
            th, td {{ padding: 0.7rem; text-align: right; border-bottom: 1px solid #334155; }}
            th {{ background: #0369a1; color: #fff; }}
        </style>
    </head>
    <body>
        <div class="wrap">
            <h1>🔎 لوحة بيانات بوت OSINT</h1>
            <div class="grid">
                <div class="box"><span>السجلات المحفوظة</span><h2>{rec_count}</h2></div>
                <div class="box"><span>عمليات الفحص</span><h2>{log_count}</h2></div>
            </div>
            <form method="get" action="/">
                <input type="text" name="q" value="{q}" placeholder="ابحث بالاسم أو الرقم أو الملاحظة...">
                <button type="submit">بحث</button>
            </form>
            <table>
                <thead><tr><th>الاسم</th><th>الرقم</th><th>الدولة</th><th>المشغل</th><th>التاريخ</th></tr></thead>
                <tbody>{rows}</tbody>
            </table>
        </div>
    </body>
    </html>
    """


@app.get("/set-webhook")
async def set_webhook():
    if not BOT_TOKEN or not BASE_URL:
        raise HTTPException(status_code=400, detail="اضبط BOT_TOKEN و BASE_URL أولاً")
    url = f"{BASE_URL}/webhook/{WEBHOOK_SECRET}"
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.post(f"{TELEGRAM_API}/setWebhook", json={"url": url})
    return {"webhook_url": url, "response": res.json()}


@app.post("/webhook/{secret}")
async def webhook(secret: str, request: Request):
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Forbidden")

    data = await request.json()
    msg = data.get("message")
    if not msg or "text" not in msg:
        return {"ok": True}

    chat_id = msg["chat"]["id"]
    text = msg["text"].strip()

    if text == "/start":
        await send_msg(
            chat_id,
            "<b>أهلاً بك في بوت الفحص والمصادر المفتوحة (OSINT)</b>\n\n"
            "الأوامر المتاحة:\n"
            "• <code>/phone +9677XXXXXXX</code> — تحليل رقم دولي وروابط البحث المفتوحة\n"
            "• <code>/name الاسم الكامل</code> — روابط البحث المفتوح بالاسم\n"
            "• <code>/add الاسم | +9677XXXXXXX | ملاحظة</code> — حفظ سجل في قاعدة البيانات\n"
            "• <code>/search كلمة_أو_رقم</code> — البحث في سجلاتك المحفوظة",
        )

    elif text.startswith("/phone "):
        raw = text.replace("/phone ", "", 1).strip()
        log_query(chat_id, "phone", raw)
        try:
            info = analyze_phone(raw)
            links = build_osint_links(info["e164"])
            await send_msg(
                chat_id,
                f"📱 <b>نتيجة تحليل الرقم:</b>\n"
                f"• الصيغة الدولية: <code>{info['intl']}</code>\n"
                f"• الصلاحية القياسية: {'✅ صالح' if info['valid'] else '⚠️ غير مؤكد'}\n"
                f"• الدولة/المنطقة: {info['country']}\n"
                f"• المشغل القياسي: {info['operator']}\n"
                f"• المنطقة الزمنية: {info['timezone']}\n\n"
                f"🔗 <b>روابط المصادر المفتوحة:</b>\n{links}",
            )
        except Exception:
            await send_msg(chat_id, "⚠️ صيغة الرقم غير صحيحة. اكتب الرقم مع رمز الدولة مثل: <code>/phone +967770000000</code>")

    elif text.startswith("/name "):
        target_name = text.replace("/name ", "", 1).strip()
        log_query(chat_id, "name", target_name)
        links = build_osint_links(target_name)
        await send_msg(
            chat_id,
            f"👤 <b>استعلام المصادر المفتوحة للاسم:</b> <code>{target_name}</code>\n\n"
            f"🔗 <b>روابط البحث المنسقة:</b>\n{links}",
        )

    elif text.startswith("/add "):
        parts = [p.strip() for p in text.replace("/add ", "", 1).split("|")]
        if len(parts) < 2:
            await send_msg(chat_id, "استخدم الصيغة: <code>/add الاسم | +9677XXXXXXX | ملاحظة</code>")
            return {"ok": True}
        name_val = parts[0]
        phone_val = parts[1]
        note_val = parts[2] if len(parts) > 2 else ""
        country_val, op_val = "غير محدد", "غير محدد"
        try:
            p_info = analyze_phone(phone_val)
            phone_val = p_info["e164"]
            country_val = p_info["country"]
            op_val = p_info["operator"]
        except Exception:
            pass
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO records (full_name, phone, country, operator, notes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name_val, phone_val, country_val, op_val, note_val, now),
            )
            conn.commit()
        await send_msg(chat_id, f"✅ تم حفظ السجل: <b>{name_val}</b> ({phone_val})")

    elif text.startswith("/search "):
        kw = f"%{text.replace('/search ', '', 1).strip()}%"
        with sqlite3.connect(DB_PATH) as conn:
            matches = conn.execute(
                "SELECT full_name, phone, country, operator, notes FROM records WHERE full_name LIKE ? OR phone LIKE ? OR notes LIKE ? LIMIT 10",
                (kw, kw, kw),
            ).fetchall()
        if not matches:
            await send_msg(chat_id, "لا توجد نتائج مطابقة في سجلاتك المحفوظة.")
        else:
            out = "\n\n".join(
                f"• <b>{m[0]}</b> | <code>{m[1]}</code>\n  الدولة: {m[2]} | المشغل: {m[3]}\n  ملاحظة: {m[4] or '-'}"
                for m in matches
            )
            await send_msg(chat_id, f"📂 <b>نتائج البحث في قاعدتك:</b>\n\n{out}")

    else:
        await send_msg(chat_id, "أرسل <code>/start</code> لعرض أوامر الفحص والبحث.")

    return {"ok": True}
