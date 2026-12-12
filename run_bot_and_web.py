import dns_fix
import osent_cmd
import asyncio
import sqlite3
# AUTO_IMPORTS
import os, re, json, csv, html, shlex, subprocess, threading, ipaddress, socket, traceback
import requests, httpx, phonenumbers
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import quote_plus, urlparse, parse_qs
from phonenumbers import geocoder, carrier, number_type
from phonenumbers import timezone as phone_tz
# AUTO_CONFIG
from dotenv import load_dotenv
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "osint_bot.db").strip()
OWNER_NAME = os.getenv("OWNER_NAME", "Nasr").strip()
OWNER_CHAT_ID = os.getenv("OWNER_CHAT_ID", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
# AUTO_FIX2
import shutil
from urllib.parse import quote
API_URL = TELEGRAM_API


def _is_owner_account(user_id) -> bool:
    return bool(OWNER_CHAT_ID and OWNER_CHAT_ID.isdecimal() and str(user_id) == OWNER_CHAT_ID)


OWNER_ONLY_COMMANDS = {"/sqlmap", "/redhawk"}
OWNER_ONLY_NETWORK_TOOLS = {"net_menu_sec", "net_ssl", "net_hdr", "net_url", "net_mail"}


def strip_ansi_codes(text):
    return re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", text or "")

from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
DOG_OPTION_DETAILS = {
    "0": ("0 — All", "تشغيل جميع الفحوصات المتاحة في الأداة دفعة واحدة.", "مسح استطلاعي سريع وشامل لهدف مصرّح به في خطوة واحدة.", "ملخص مجمّع يضم نتائج الوحدات الأخرى؛ قد يأخذ وقتاً أطول.", "/dog 0 الهدف_المسموح"),
    "1": ("1 — Censys", "الاستعلام عن بيانات عنوان IP أو مضيف عبر Censys.", "معرفة تفاصيل عامة منشورة عن IP لمضيف تملك صلاحية فحصه.", "بيانات تعريفية مرتبطة بالـ IP مثل الخدمات أو الشهادات إن وجدت.", "/dog 1 الهدف_المسموح"),
    "2": ("2 — NS Lookup", "البحث عن خوادم الأسماء (Name Servers) المسؤولة عن النطاق.", "التحقق من مزود DNS أو خوادم الأسماء لنطاق معين.", "قائمة بأسماء خوادم NS الخاصة بالنطاق.", "/dog 2 الهدف_المسموح"),
    "3": ("3 — Port Scan", "فحص المنافذ TCP الأكثر شيوعاً على الهدف.", "فحص مضيف مسموح لك باختباره لمعرفة المنافذ الشائعة المفتوحة.", "أرقام المنافذ التي استجابت أو ظهرت مفتوحة.", "/dog 3 الهدف_المسموح"),
    "4": ("4 — Detect CMS", "محاولة معرفة نظام إدارة المحتوى (CMS) المستخدم في الموقع.", "فحص موقع ويب مسموح به لمعرفة نظامه (مثل ووردبريس وغيرها).", "اسم نظام إدارة المحتوى المكتشف أو عدم التعرّف عليه.", "/dog 4 الهدف_المسموح"),
    "5": ("5 — Whois Lookup", "الاستعلام عن بيانات تسجيل النطاق (Whois).", "معرفة معلومات تسجيل نطاق مسموح بفحصه والتواريخ الظاهرة.", "حقول سجل Whois للنطاق (قد تكون بعض البيانات مخفية).", "/dog 5 الهدف_المسموح"),
    "6": ("6 — Detect Honeypot", "التحقق عبر Shodan مما إذا كان الهدف يبدو كـ Honeypot.", "فحص IP مسموح به للتأكد من طبيعة الاستجابة أو وجود مؤشرات Honeypot.", "نتيجة تقديرية أو مؤشر من المصدر الخارجي حول احتمالية كونه Honeypot.", "/dog 6 الهدف_المسموح"),
    "7": ("7 — Find Subdomains", "البحث عن النطاقات الفرعية (Subdomains) المرتبطة بالنطاق الأساسي.", "حصر النطاقات الفرعية التابعة لنطاق مصرح لك بفحصه.", "قائمة بالنطاقات الفرعية التي تم العثور عليها.", "/dog 7 الهدف_المسموح"),
    "8": ("8 — Reverse IP Lookup", "البحث العكسي عن النطاقات المستضافة على نفس عنوان IP.", "فحص عنوان IP لمعرفة النطاقات المرتبطة به إن أتاح المصدر ذلك.", "قائمة بأسماء النطاقات المرتبطة بالعنوان أو عدم وجود نتائج.", "/dog 8 الهدف_المسموح"),
    "9": ("9 — Detect Technologies", "كشف التقنيات والأدوات البرمجية المستخدمة في الموقع.", "فحص موقع ويب مسموح به لمعرفة المكتبات أو الخوادم أو التقنيات الظاهرة.", "قائمة بأسماء التقنيات أو الأطر أو الخوادم المكتشفة.", "/dog 9 الهدف_المسموح"),
}


def write_bot_log(event_type: str, details: str) -> None:
    """حفظ سجل زمني للعمليات والأوامر في ملف bot_activity.log."""
    from datetime import datetime
    from pathlib import Path

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_path = Path("bot_activity.log")
    clean_details = " | ".join((details or "").strip().splitlines())[:1000]
    with log_path.open("a", encoding="utf-8") as f:
        f.write(f"[{ts}] [{event_type}] {clean_details}\n")


def handle_logs_command(chat_id: int | str) -> None:
    """عرض آخر الأسطر المحفوظة في ملف السجلات bot_activity.log داخل تيليجرام."""
    from pathlib import Path

    log_path = Path("bot_activity.log")
    if not log_path.exists():
        send_msg(chat_id, "📄 لا توجد سجلات محفوظة حتى الآن في <code>bot_activity.log</code>.", parse_mode="HTML")
        return

    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        send_msg(chat_id, "📄 ملف السجلات فارغ حالياً.", parse_mode="HTML")
        return

    tail_text = "\n".join(lines[-20:])[-3200:]
    safe_tail = tail_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    send_msg(chat_id, f"📄 <b>آخر السجلات المحفوظة:</b>\n<pre>{safe_tail}</pre>", parse_mode="HTML")


def find_recondog_script() -> str | None:
    """البحث عن ملف تشغيل ReconDog داخل المسارات المعروفة."""
    import os, shutil

    candidates = [
        os.path.expanduser("~/ReconDog/dog"),
        os.path.expanduser("~/ReconDog/dog.py"),
        "/data/data/com.itsaky.androidide/files/home/ReconDog/dog",
        "/data/data/com.itsaky.androidide/files/home/ReconDog/dog.py",
        "/data/data/com.itsaky.androidide/files/home/recondog.py",
        "/data/data/com.itsaky.androidide/files/usr/bin/recondog",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return shutil.which("recondog") or shutil.which("dog")


def format_recondog_output(raw_text: str, option_num: str, target: str) -> str:
    """ترتيب وتنظيف مخرجات ReconDog لتسهيل قراءتها في تيليجرام."""
    import re

    cleaned = strip_ansi_codes(raw_text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    prev_blank = False
    for ln in cleaned.splitlines():
        s = re.sub(r"[ \t]+", " ", ln).strip()
        if not s:
            if not prev_blank:
                lines.append("")
            prev_blank = True
            continue
        lines.append(s)
        prev_blank = False

    body = "\n".join(lines).strip()
    if not body:
        body = "لم ترد مخرجات نصية واضحة لهذا الخيار."
    if len(body) > 3200:
        body = body[:3200] + "\n... [تم اختصار النص الطويل لتناسب رسالة تيليجرام]"

    safe_body = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        f"🐶 <b>نتائج ReconDog</b>\n"
        f"• <b>الهدف:</b> <code>{target}</code>\n"
        f"• <b>الخيار:</b> <code>{option_num}</code>\n"
        f"━━━━━━━━━━━━━━\n"
        f"<pre>{safe_body}</pre>"
    )


def run_security_tool(
    tool_name: str,
    args: list[str] | None = None,
    timeout: int = 60,
    stdin_data: str = "",
    target: str = "",
) -> str:
    """تشغيل ReconDog أو أداة فحص محددة من المسار الفعلي مع تنظيف رموز الألوان."""
    import os, shutil, subprocess

    args = list(args or [])
    if tool_name.lower() in ("recondog", "dog"):
        if target and "." in target:
            try:
                from domain_recon import run as _dr
                d = target.strip().lower().replace("https://", "").replace("http://", "").split("/")[0]
                r = _dr(d)
                rd = r.get("rdap", {})
                ln = ["🌐 " + d]
                if r.get("rdap_error"):
                    ln.append("RDAP: " + r["rdap_error"])
                else:
                    ln.append("الحالة: " + ", ".join(rd.get("status") or []))
                    ln.append("التسجيل: " + str(rd.get("registration")))
                    ln.append("الانتهاء: " + str(rd.get("expiration")))
                    ln.append("خوادم الأسماء: " + ", ".join(rd.get("nameservers") or []))
                ips = r.get("dns", {}).get("ips")
                if ips:
                    ln.append("العناوين: " + ", ".join(ips))
                return "\n".join(ln)
            except Exception as exc:
                return f"تعذر فحص النطاق: {exc}"
        script_path = find_recondog_script()
        if not script_path:
            return "تعذر العثور على مجلد ~/ReconDog/dog. نفّذ أمر التثبيت أولاً."

        option_num = ""
        if stdin_data:
            first_line = stdin_data.splitlines()[0].strip()
            if first_line.isdigit():
                option_num = first_line

        if target and option_num:
            cmd = ["python3", script_path, "-t", target, "-c", option_num]
            payload = "0\n\n"
        elif target:
            cmd = ["python3", script_path, "-t", target, "-c", "1"]
            payload = "0\n\n"
        else:
            cmd = ["python3", script_path, *args]
            payload = (stdin_data or "0\n") + ("\n" * 5)

        try:
            proc = subprocess.run(cmd, input=payload, text=True, capture_output=True, timeout=timeout)
            raw_out = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
        except subprocess.TimeoutExpired as exc:
            partial = ""
            if exc.stdout:
                partial += exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else str(exc.stdout)
            if exc.stderr:
                partial += "\n" + (exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else str(exc.stderr))
            raw_out = (partial.strip() + "\n[انتهت مهلة الانتظار وتم إرجاع ما تم جمعه]").strip()
        except Exception as exc:
            return f"تعذر تشغيل ReconDog: {exc}"

        cleaned = strip_ansi_codes(raw_out)
        return cleaned[:3500] if cleaned else "انتهى تشغيل ReconDog دون مخرجات نصية."

    binary = shutil.which(tool_name)
    if not binary:
        for candidate in (
            f"/data/data/com.itsaky.androidide/files/usr/bin/{tool_name}",
            f"/data/data/com.itsaky.androidide/files/home/{tool_name}.py",
        ):
            if os.path.exists(candidate):
                binary = candidate
                break
    if not binary:
        return f"الأداة {tool_name} غير موجودة في المسار الافتراضي."

    cmd = ["python3", binary, *args] if binary.endswith(".py") else [binary, *args]
    payload = (stdin_data or (f"{target}\n" if target else "")) + ("\n" * 4)
    try:
        proc = subprocess.run(cmd, input=payload, text=True, capture_output=True, timeout=timeout)
        raw_out = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
    except Exception as exc:
        return f"تعذر تشغيل {tool_name}: {exc}"
    cleaned = strip_ansi_codes(raw_out)
    return cleaned[:3500] if cleaned else f"انتهى تشغيل {tool_name} دون مخرجات نصية."


def build_dog_menu_markup() -> dict:
    """بناء لوحة أزرار تفاعلية لخيارات ReconDog."""
    keys = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"]
    rows = []
    for i in range(0, len(keys), 2):
        row = []
        for k in keys[i : i + 2]:
            title = DOG_OPTION_DETAILS[k][0]
            row.append({"text": title, "callback_data": f"dog_info:{k}"})
        rows.append(row)
    rows.append([{"text": "📄 عرض السجلات (/logs)", "callback_data": "show_logs"}])
    rows.append([{"text": "🌐 رابط الويب المحلي", "callback_data": "show_web_url"}])
    return {"inline_keyboard": rows}


def send_rich_menu(chat_id: int | str) -> None:
    """إرسال قائمة الأزرار التفاعلية إلى تيليجرام."""
    payload = {
        "chat_id": chat_id,
        "text": "📋 <b>قائمة خيارات ReconDog والأدوات:</b>\nاضغط على أي خيار لتظهر لك جميع تفاصيله، استخدامه، مخرجاته، وأمر التشغيل الجاهز له.",
        "parse_mode": "HTML",
        "reply_markup": build_dog_menu_markup(),
    }
    try:
        requests.post(f"{API_URL}/sendMessage", json=payload, timeout=20)
    except Exception as exc:
        write_bot_log("MENU_ERR", f"chat={chat_id} err={exc}")


def answer_callback(callback_query_id: str, text: str = "") -> None:
    """الرد الفوري على ضغطة زر في تيليجرام لإزالة مؤشر التحميل."""
    try:
        requests.post(
            f"{API_URL}/answerCallbackQuery",
            json={"callback_query_id": callback_query_id, "text": text[:180], "show_alert": False},
            timeout=15,
        )
    except Exception:
        pass


def handle_callback_query(cq: dict) -> None:
    """معالجة الضغط على أي زر في القائمة وإظهار كل تفاصيله."""
    cq_id = cq.get("id", "")
    data = (cq.get("data") or "").strip()
    msg = cq.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    if not chat_id:
        answer_callback(cq_id)
        return

    if data.startswith("dog_info:"):
        opt = data.split(":", 1)[1].strip()
        info = DOG_OPTION_DETAILS.get(opt)
        answer_callback(cq_id, f"تفاصيل الخيار {opt}")
        if not info:
            send_msg(chat_id, f"الخيار {opt} غير معروف.", parse_mode="HTML")
            return
        name, desc, when_use, out_desc, _ = info
        details_msg = (
            f"📌 <b>{name}</b>\n"
            f"━━━━━━━━━━━━━━\n"
            f"• <b>الوظيفة:</b> {desc}\n"
            f"• <b>متى يُستخدم:</b> {when_use}\n"
            f"• <b>ماذا يخرج:</b> {out_desc}\n"
            "• معلومات تعريفية فقط؛ لا يتم تشغيل فحص من هذه القائمة.\n"
            "المصدر: وصف خيارات ReconDog في المشروع."
        )
        write_bot_log("MENU_SELECT", f"chat={chat_id} opt={opt}")
        send_msg(chat_id, details_msg, parse_mode="HTML")
        return

    if data == "show_logs":
        answer_callback(cq_id, "جاري عرض السجلات")
        handle_logs_command(chat_id)
        return

    if data == "show_web_url":
        answer_callback(cq_id, "رابط الويب المحلي")
        send_msg(
            chat_id,
            "🌐 <b>واجهة الويب المحلية:</b>\n<code>http://127.0.0.1:8000</code>\nافتح هذا الرابط في متصفح الهاتف والسكربت يعمل في طرفية AndroidIDE.",
            parse_mode="HTML",
        )
        return

    answer_callback(cq_id)


def handle_dog_command(chat_id: int | str, raw_text: str) -> None:
    """تشغيل ReconDog مع دعم تمرير رقم الخيار والهدف مثل: /dog 2 example.org أو /dog example.org"""
    parts = (raw_text or "").strip().split()
    if len(parts) < 2:
        send_msg(
            chat_id,
            "🐶 <b>طريقة استخدام أمر /dog:</b>\n"
            "• مع تحديد رقم الخيار: <code>/dog رقم_الخيار الهدف</code>\n"
            "  مثال: <code>/dog 2 example.org</code>\n"
            "• بالهدف فقط (افتراضي 1): <code>/dog الهدف</code>\n"
            "  مثال: <code>/dog example.org</code>\n"
            "الخيارات: 0 الكل، 1 Censys، 2 NS، 3 المنافذ، 4 CMS، 5 Whois، 6 Honeypot، 7 Subdomains، 8 Reverse IP، 9 التقنيات.",
            parse_mode="HTML",
        )
        return

    if parts[1].isdigit() and len(parts) >= 3:
        option_num = parts[1]
        target = " ".join(parts[2:]).strip()
    elif parts[1].isdigit() and len(parts) == 2:
        send_msg(
            chat_id,
            "⚠️ أدخلت رقم الخيار فقط دون الهدف.\nاكتب: <code>/dog " + parts[1] + " الهدف</code>",
            parse_mode="HTML",
        )
        return
    else:
        option_num = "1"
        target = " ".join(parts[1:]).strip()

    stdin_seq = f"{option_num}\n{target}\n0\n"
    send_msg(
        chat_id,
        f"⏳ جارٍ تشغيل ReconDog | الخيار: <code>{option_num}</code> | الهدف: <code>{target}</code>...",
        parse_mode="HTML",
    )
    write_bot_log("DOG_START", f"chat={chat_id} opt={option_num} target={target}")
    output = run_security_tool("recondog", [], timeout=60, stdin_data=stdin_seq, target=target)
    write_bot_log("DOG_DONE", f"chat={chat_id} target={target} len={len(output)}")
    send_msg(chat_id, format_recondog_output(output, option_num, target), parse_mode="HTML")



def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def normalize_ar(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = re.sub(r"[إأآا]", "ا", text)
    text = re.sub(r"ى", "ي", text)
    text = re.sub(r"ة", "ه", text)
    return " ".join(text.strip().lower().split())


def line_type_ar(num_type: int) -> str:
    mapping = {
        phonenumbers.PhoneNumberType.MOBILE: "موبايل",
        phonenumbers.PhoneNumberType.FIXED_LINE: "هاتف أرضي",
        phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "أرضي أو موبايل",
        phonenumbers.PhoneNumberType.TOLL_FREE: "مجاني",
        phonenumbers.PhoneNumberType.PREMIUM_RATE: "تعرفة مميزة",
        phonenumbers.PhoneNumberType.VOIP: "VoIP / إنترنت",
        phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "رقم شخصي",
        phonenumbers.PhoneNumberType.PAGER: "نداء آلي",
        phonenumbers.PhoneNumberType.UAN: "رقم موحد",
    }
    return mapping.get(num_type, "غير محدد")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT,
                norm_name TEXT,
                phone TEXT,
                phone_intl TEXT,
                country TEXT,
                operator TEXT,
                line_type TEXT,
                timezone TEXT,
                is_valid INTEGER DEFAULT 0,
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS phone_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT NOT NULL,
                platform TEXT NOT NULL,
                account TEXT NOT NULL,
                note TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(phone, platform, account)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS phone_names (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT NOT NULL,
                alias_name TEXT NOT NULL,
                norm_alias TEXT NOT NULL,
                source_label TEXT DEFAULT 'إدخال يدوي',
                created_at TEXT NOT NULL,
                UNIQUE(phone, norm_alias)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS phone_lookups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                raw_input TEXT NOT NULL,
                e164 TEXT,
                intl_format TEXT,
                country_name TEXT,
                carrier_name TEXT,
                line_type TEXT,
                timezones TEXT,
                is_valid INTEGER DEFAULT 0,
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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS web_pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                url TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE(chat_id, url)
            )
        """)

        existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
        migrations = {
            "norm_name": "ALTER TABLE records ADD COLUMN norm_name TEXT",
            "phone_intl": "ALTER TABLE records ADD COLUMN phone_intl TEXT",
            "line_type": "ALTER TABLE records ADD COLUMN line_type TEXT",
            "timezone": "ALTER TABLE records ADD COLUMN timezone TEXT",
            "is_valid": "ALTER TABLE records ADD COLUMN is_valid INTEGER DEFAULT 0",
            "updated_at": "ALTER TABLE records ADD COLUMN updated_at TEXT",
        }
        for col, sql in migrations.items():
            if col not in existing_cols:
                conn.execute(sql)

        # مزامنة الأسماء القديمة من records إلى phone_names
        old_rows = conn.execute(
            "SELECT full_name, phone, created_at FROM records WHERE full_name IS NOT NULL AND full_name != ''"
        ).fetchall()
        for full_name, phone, created_at in old_rows:
            p_key = (phone or "").strip() or f"NO_PHONE:{normalize_ar(full_name)}"
            n_alias = normalize_ar(full_name)
            if n_alias:
                conn.execute(
                    "INSERT OR IGNORE INTO phone_names (phone, alias_name, norm_alias, source_label, created_at) VALUES (?, ?, ?, ?, ?)",
                    (p_key, full_name.strip(), n_alias, "سجل سابق", created_at or now_utc()),
                )

        conn.execute("CREATE INDEX IF NOT EXISTS idx_records_phone ON records(phone)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_phone_names_phone ON phone_names(phone)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_phone_names_norm ON phone_names(norm_alias)")
        conn.commit()


def log_query(chat_id: int, q_type: str, q_val: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO logs (chat_id, query_type, query_value, created_at) VALUES (?, ?, ?, ?)",
            (chat_id, q_type, q_val, now_utc()),
        )
        conn.commit()


def analyze_phone_full(raw_phone: str, save_lookup: bool = True) -> dict:
    cleaned = raw_phone.strip()
    if not cleaned.startswith("+"):
        cleaned = "+" + cleaned
    parsed = phonenumbers.parse(cleaned, None)
    is_valid = phonenumbers.is_valid_number(parsed)
    e164_fmt = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    intl_fmt = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    country_name = geocoder.description_for_number(parsed, "ar") or "غير محدد"
    carrier_name = carrier.name_for_number(parsed, "ar") or "غير محدد"
    l_type = line_type_ar(number_type(parsed))
    tz_list = phone_tz.time_zones_for_number(parsed)
    tz_str = ", ".join(tz_list) if tz_list else "غير محدد"

    info = {
        "raw_input": raw_phone.strip(),
        "e164": e164_fmt,
        "intl": intl_fmt,
        "country": country_name,
        "operator": carrier_name,
        "line_type": l_type,
        "timezone": tz_str,
        "valid": is_valid,
    }

    if save_lookup:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO phone_lookups (
                    raw_input, e164, intl_format, country_name, carrier_name,
                    line_type, timezones, is_valid, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    info["raw_input"], info["e164"], info["intl"], info["country"],
                    info["operator"], info["line_type"], info["timezone"],
                    int(is_valid), now_utc(),
                ),
            )
            conn.commit()

    return info


def add_alias_to_phone(phone_key: str, alias_name: str, source_label: str = "تسمية مسجلة"):
    clean_alias = alias_name.strip()
    norm_alias = normalize_ar(clean_alias)
    if not clean_alias or not norm_alias:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO phone_names (phone, alias_name, norm_alias, source_label, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (phone_key.strip(), clean_alias, norm_alias, source_label, now_utc()),
        )
        conn.commit()


def get_aliases_for_phone(phone_key: str) -> list[str]:
    if not phone_key:
        return []
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT DISTINCT alias_name FROM phone_names WHERE phone = ? ORDER BY id ASC",
            (phone_key.strip(),),
        ).fetchall()
    return [r[0] for r in rows if r[0]]


def upsert_record(name_val: str, raw_phone: str, note_val: str = "", source_label: str = "إدخال مباشر") -> dict:
    clean_name = name_val.strip()
    norm_n = normalize_ar(clean_name)
    ts = now_utc()

    phone_e164 = ""
    phone_intl = raw_phone.strip()
    country_val = "غير محدد"
    op_val = "غير محدد"
    line_val = "غير محدد"
    tz_val = "غير محدد"
    valid_int = 0

    try:
        p = analyze_phone_full(raw_phone, save_lookup=False)
        phone_e164 = p["e164"]
        phone_intl = p["intl"]
        country_val = p["country"]
        op_val = p["operator"]
        line_val = p["line_type"]
        tz_val = p["timezone"]
        valid_int = int(p["valid"])
    except Exception:
        phone_e164 = raw_phone.strip()

    key_for_aliases = phone_e164 or f"NO_PHONE:{norm_n}"
    if clean_name:
        add_alias_to_phone(key_for_aliases, clean_name, source_label)

    with sqlite3.connect(DB_PATH) as conn:
        existing = conn.execute(
            "SELECT id, full_name, notes FROM records WHERE phone = ? ORDER BY id ASC LIMIT 1",
            (phone_e164,),
        ).fetchone() if phone_e164 else None

        if existing:
            rec_id, old_name, old_notes = existing
            merged_notes = old_notes or ""
            if note_val.strip() and note_val.strip() not in merged_notes:
                merged_notes = f"{merged_notes} | {note_val.strip()}".strip(" |")
            all_names = get_aliases_for_phone(key_for_aliases)
            display_names = "، ".join(all_names) if all_names else (clean_name or old_name or "-")
            conn.execute(
                """
                UPDATE records
                SET full_name = ?, norm_name = ?, phone_intl = ?, country = ?,
                    operator = ?, line_type = ?, timezone = ?, is_valid = ?,
                    notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    display_names, normalize_ar(display_names), phone_intl, country_val,
                    op_val, line_val, tz_val, valid_int, merged_notes, ts, rec_id,
                ),
            )
            conn.commit()
            return {"phone": phone_e164, "aliases": all_names, "is_update": True}
        else:
            conn.execute(
                """
                INSERT INTO records (
                    full_name, norm_name, phone, phone_intl, country, operator,
                    line_type, timezone, is_valid, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_name or "-", norm_n, phone_e164, phone_intl, country_val,
                    op_val, line_val, tz_val, valid_int, note_val.strip(), ts, ts,
                ),
            )
            conn.commit()
            all_names = get_aliases_for_phone(key_for_aliases)
            return {"phone": phone_e164, "aliases": all_names, "is_update": False}


def search_all(query_str: str, limit: int = 20) -> list[dict]:
    q_raw = query_str.strip()
    q_norm = normalize_ar(q_raw)
    like_raw = f"%{q_raw}%"
    like_norm = f"%{q_norm}%"

    matched_phones: list[str] = []
    with sqlite3.connect(DB_PATH) as conn:
        # 1. البحث في الأسماء والتسميات المرتبطة بالأرقام
        alias_phones = conn.execute(
            """
            SELECT DISTINCT phone FROM phone_names
            WHERE alias_name LIKE ? OR norm_alias LIKE ? OR phone LIKE ?
            """,
            (like_raw, like_norm, like_raw),
        ).fetchall()
        for (ph,) in alias_phones:
            if ph and ph not in matched_phones:
                matched_phones.append(ph)

        # 2. البحث في سجلات records والملاحظات والدولة والمشغل
        rec_phones = conn.execute(
            """
            SELECT DISTINCT phone FROM records
            WHERE full_name LIKE ? OR norm_name LIKE ? OR phone LIKE ?
               OR notes LIKE ? OR country LIKE ? OR operator LIKE ?
            ORDER BY id DESC
            """,
            (like_raw, like_norm, like_raw, like_raw, like_raw, like_raw),
        ).fetchall()
        for (ph,) in rec_phones:
            if ph and ph not in matched_phones:
                matched_phones.append(ph)

        results = []
        for ph in matched_phones[:limit]:
            rec = conn.execute(
                """
                SELECT full_name, phone, phone_intl, country, operator, line_type, timezone, notes, updated_at
                FROM records WHERE phone = ? ORDER BY id DESC LIMIT 1
                """,
                (ph,),
            ).fetchone()
            aliases = [
                r[0] for r in conn.execute(
                    "SELECT DISTINCT alias_name FROM phone_names WHERE phone = ? ORDER BY id ASC",
                    (ph,),
                ).fetchall()
            ]
            if rec:
                results.append({
                    "phone": rec[1] or ph,
                    "intl": rec[2] or ph,
                    "country": rec[3] or "غير محدد",
                    "operator": rec[4] or "غير محدد",
                    "line_type": rec[5] or "غير محدد",
                    "timezone": rec[6] or "غير محدد",
                    "notes": rec[7] or "-",
                    "updated_at": rec[8] or "-",
                    "aliases": aliases if aliases else ([rec[0]] if rec[0] else []),
                })
            else:
                results.append({
                    "phone": ph,
                    "intl": ph,
                    "country": "غير محدد",
                    "operator": "غير محدد",
                    "line_type": "غير محدد",
                    "timezone": "غير محدد",
                    "notes": "-",
                    "updated_at": "-",
                    "aliases": aliases,
                })
        if q_raw:
            page_rows = conn.execute(
                """
                SELECT url, title, content FROM web_pages
                WHERE url LIKE ? OR title LIKE ? OR content LIKE ?
                ORDER BY id DESC LIMIT ?
                """,
                (like_raw, like_raw, like_raw, limit),
            ).fetchall()
            for url, title, content in page_rows:
                content = content or ""
                match_at = content.casefold().find(q_raw.casefold())
                if match_at < 0:
                    match_at = 0
                start = max(0, match_at - 100)
                end = min(len(content), match_at + max(len(q_raw), 1) + 140)
                snippet = content[start:end]
                if start:
                    snippet = "…" + snippet
                if end < len(content):
                    snippet += "…"
                results.append({
                    "type": "web_page",
                    "url": url,
                    "title": title or url,
                    "snippet": snippet,
                })
        return results


def build_osint_links(query: str) -> str:
    q = quote_plus(f'"{query}"')
    return (
        f"• <a href='https://www.google.com/search?q={q}'>بحث Google المباشر</a>\n"
        f"• <a href='https://duckduckgo.com/?q={q}'>بحث DuckDuckGo</a>\n"
        f"• <a href='https://www.google.com/search?q={quote_plus(query)}+site:linkedin.com'>بحث LinkedIn</a>\n"
        f"• <a href='https://www.google.com/search?q={quote_plus(query)}+site:x.com+OR+site:facebook.com'>بحث المنصات العامة</a>"
    )


def render_dashboard(q: str = "") -> str:
    with sqlite3.connect(DB_PATH) as conn:
        rec_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        alias_count = conn.execute("SELECT COUNT(*) FROM phone_names").fetchone()[0]
        log_count = conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0]

        if q.strip():
            items = search_all(q.strip(), limit=30)
        else:
            phones = [
                r[0] for r in conn.execute(
                    "SELECT phone FROM records ORDER BY id DESC LIMIT 20"
                ).fetchall() if r[0]
            ]
            items = []
            for ph in phones:
                found = search_all(ph, limit=1)
                if found:
                    items.extend(found)

    rows_html = []
    for it in items:
        if it.get("type") == "web_page":
            page_title = html.escape(it["title"])
            page_url = html.escape(it["url"], quote=True)
            page_snippet = html.escape(it["snippet"])
            rows_html.append(
                f"<tr><td colspan='2'><a href='{page_url}' target='_blank' rel='noopener noreferrer'>{page_title}</a>"
                f"<br><small>{page_snippet}</small></td>"
                "<td colspan='5'>صفحة محفوظة</td></tr>"
            )
            continue
        names_badge = " ، ".join(
            f"<span class='tag'>{html.escape(a)}</span>" for a in it["aliases"]
        ) or "-"
        rows_html.append(
            f"<tr>"
            f"<td dir='ltr'><b>{html.escape(it['phone'])}</b></td>"
            f"<td>{names_badge}</td>"
            f"<td>{html.escape(it['country'])}</td>"
            f"<td>{html.escape(it['operator'])}</td>"
            f"<td>{html.escape(it['line_type'])}</td>"
            f"<td>{html.escape(it['notes'])}</td>"
            f"<td>{html.escape(it['updated_at'])}</td>"
            f"</tr>"
        )
    rows = "".join(rows_html) or "<tr><td colspan='7'>لا توجد سجلات مطابقة</td></tr>"

    safe_q = html.escape(q)
    safe_owner = html.escape(OWNER_NAME)
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>قاعدة بيانات OSINT — {safe_owner}</title>
    <style>
        body {{ font-family: system-ui, sans-serif; background: #0b1120; color: #e2e8f0; margin: 0; padding: 1.2rem; }}
        .wrap {{ max-width: 1050px; margin: auto; }}
        .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.8rem; margin: 1rem 0; }}
        .box {{ background: #1e293b; padding: 0.9rem 1rem; border-radius: 10px; border: 1px solid #334155; }}
        .box h2 {{ margin: 0.25rem 0 0; color: #38bdf8; }}
        form {{ display: flex; gap: 0.5rem; margin-bottom: 1rem; }}
        input {{ flex: 1; padding: 0.7rem; border-radius: 8px; border: 1px solid #334155; background: #1e293b; color: #fff; }}
        button {{ padding: 0.7rem 1.2rem; border-radius: 8px; border: none; background: #0284c7; color: #fff; cursor: pointer; }}
        .tbl-wrap {{ overflow-x: auto; border-radius: 10px; }}
        table {{ width: 100%; border-collapse: collapse; background: #1e293b; font-size: 0.88rem; }}
        th, td {{ padding: 0.65rem; text-align: right; border-bottom: 1px solid #334155; }}
        th {{ background: #0369a1; color: #fff; }}
        .tag {{ display: inline-block; background: #0f172a; border: 1px solid #38bdf8; color: #bae6fd; padding: 0.15rem 0.45rem; border-radius: 6px; margin: 0.1rem; }}
    </style>
</head>
<body>
    <div class="wrap">
        <h1>🔎 قاعدة بيانات OSINT والأسماء المرتبطة — {safe_owner}</h1>
        <div class="grid">
            <div class="box"><span>الأرقام والسجلات</span><h2>{rec_count}</h2></div>
            <div class="box"><span>الأسماء والتسميات</span><h2>{alias_count}</h2></div>
            <div class="box"><span>عمليات الفحص</span><h2>{log_count}</h2></div>
        </div>
        <form method="get" action="/">
            <input type="text" name="q" value="{safe_q}" placeholder="ابحث بالرقم أو بأي اسم مسجل عليه أو ملاحظة...">
            <button type="submit">بحث</button>
        </form>
        <div class="tbl-wrap">
            <table>
                <thead>
                    <tr>
                        <th>الرقم</th>
                        <th>كل الأسماء والتسميات المسجلة عليه</th>
                        <th>الدولة</th>
                        <th>المشغل</th>
                        <th>النوع</th>
                        <th>الملاحظات</th>
                        <th>آخر تحديث</th>
                    </tr>
                </thead>
                <tbody>{rows}</tbody>
            </table>
        </div>
    </div>
" + _DNS_WHOIS_HTML_SNIPPET + "</body>
</html>"""

# === AUTHORIZED_DNS_WHOIS_INTEGRATION ===
import json as _json
import re as _re
import socket as _socket
import subprocess as _subprocess
from urllib.parse import parse_qs as _parse_qs, urlparse as _urlparse

_DOMAIN_RE = _re.compile(r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))+\.?$")

def _normalize_authorized_domain(raw_domain: str) -> str:
    val = (raw_domain or "").strip().lower()
    if "://" in val:
        val = _urlparse(val).hostname or ""
    val = val.split("/")[0].split(":")[0].strip(".")
    if not _DOMAIN_RE.match(val):
        raise ValueError("صيغة النطاق غير صالحة. أدخل نطاقاً صحيحاً مثل github.com")
    return val

def _query_dns_records(domain: str) -> dict:
    records = {"A": [], "AAAA": [], "NS": [], "MX": [], "TXT": []}
    try:
        import dns.resolver as _dns_resolver
        resolver = _dns_resolver.Resolver()
        resolver.lifetime = 4.0
        for rtype in records.keys():
            try:
                ans = resolver.resolve(domain, rtype)
                records[rtype] = [str(r.to_text()).strip('"') for r in ans]
            except Exception:
                records[rtype] = []
        return records
    except Exception:
        try:
            infos = _socket.getaddrinfo(domain, None)
            ips = sorted({item[4][0] for item in infos if item and item[4]})
            records["A"] = ips
        except Exception as exc:
            records["error"] = str(exc)
        return records

def _query_whois_info(domain: str) -> str:
    try:
        import whois as _whois
        data = _whois.whois(domain)
        if data:
            formatted = "\n".join(f"{k}: {v}" for k, v in dict(data).items() if v is not None)
            if formatted.strip():
                return formatted[:4000]
    except Exception:
        pass
    try:
        proc = _subprocess.run(
            ["whois", domain],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        if out:
            return out[:4000]
    except Exception:
        pass
    return "تعذر جلب بيانات WHOIS تلقائياً (تأكد من توفر حزمة python-whois أو أداة whois في النظام)."

def perform_dns_whois_lookup(raw_domain: str) -> dict:
    domain = _normalize_authorized_domain(raw_domain)
    return {
        "ok": True,
        "domain": domain,
        "dns": _query_dns_records(domain),
        "whois": _query_whois_info(domain),
    }

_DNS_WHOIS_HTML_SNIPPET = """
<section id="dns-whois-panel" style="margin:20px 0;padding:16px;border:1px solid #334155;border-radius:10px;background:#0f172a;color:#e2e8f0;font-family:sans-serif;">
  <h3 style="margin:0 0 10px 0;">فحص DNS و WHOIS (نطاقات مصرّح بها فقط)</h3>
  <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;">
    <input id="dw-domain-input" type="text" placeholder="أدخل نطاقاً مصرّحاً به مثل github.com" style="flex:1;min-width:220px;padding:8px 12px;border-radius:6px;border:1px solid #475569;background:#1e293b;color:#f8fafc;" />
    <button id="dw-run-btn" type="button" onclick="runDnsWhoisLookup()" style="padding:8px 16px;border:none;border-radius:6px;background:#2563eb;color:#fff;cursor:pointer;">فحص النطاق</button>
  </div>
  <pre id="dw-output" style="white-space:pre-wrap;word-break:break-word;background:#020617;padding:12px;border-radius:8px;border:1px solid #1e293b;max-height:420px;overflow:auto;">جاهز للفحص...</pre>
</section>
<script>
async function runDnsWhoisLookup() {
  const inp = document.getElementById("dw-domain-input");
  const out = document.getElementById("dw-output");
  const btn = document.getElementById("dw-run-btn");
  const domain = (inp && inp.value || "").trim();
  if (!domain) {
    out.textContent = "يرجى إدخال اسم نطاق أولاً.";
    return;
  }
  btn.disabled = true;
  out.textContent = "جاري فحص DNS و WHOIS للنطاق: " + domain + " ...";
  try {
    const res = await fetch("/api/dns-whois?domain=" + encodeURIComponent(domain));
    const data = await res.json();
    if (!res.ok || !data.ok) {
      out.textContent = "خطأ: " + (data.error || "تعذر إتمام الفحص");
    } else {
      out.textContent = JSON.stringify(data, null, 2);
    }
  } catch (err) {
    out.textContent = "تعذر الاتصال بالمسار /api/dns-whois: " + err;
  } finally {
    btn.disabled = false;
  }
}
</script>
"""



class WebHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/api/dns-whois'):
            _q = _parse_qs(_urlparse(self.path).query)
            _dom = (_q.get('domain') or [''])[0]
            try:
                _payload = perform_dns_whois_lookup(_dom)
                _body = _json.dumps(_payload, ensure_ascii=False, indent=2).encode('utf-8')
                self.send_response(200)
            except Exception as _exc:
                _body = _json.dumps({'ok': False, 'error': str(_exc)}, ensure_ascii=False).encode('utf-8')
                self.send_response(400)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(_body)))
            self.end_headers()
            self.wfile.write(_body)
            return
        parsed = urlparse(self.path)
        if parsed.path == "/":
            params = parse_qs(parsed.query)
            q = params.get("q", [""])[0]
            content = render_dashboard(q).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        return


def start_web_server():
    server = ThreadingHTTPServer(("127.0.0.1", 8000), WebHandler)
    server.serve_forever()


async def send_msg(chat_id: int, text: str, reply_markup=None):
    if not BOT_TOKEN:
        return
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    async with httpx.AsyncClient(timeout=15.0) as client:
        await client.post(
            f"{TELEGRAM_API}/sendMessage",
            json=payload,
        )


PENDING_NET = {}
PENDING_MENU_INPUT = {}
MENU_CARDS = {}
MENU_CARD_BACK = {}

WELCOME_TXT = """🛡️━━━━━━━━━━━━━━━━🛡️
      نصر الرويشان | NASR CYBER
🛡️━━━━━━━━━━━━━━━━🛡️

🔐 مرحباً بكم في بوت نصر الرويشان
بوابتكم للاستطلاع الأمني وفحص البنية الرقمية بدقة وعمق.

⚡ ما يقدمه البوت:
🛰 فحص IP — الجهة المالكة ونطاق العناوين
🔌 MAC — الشركة المصنّعة للجهاز
🌍 النطاقات — التسجيل والانتهاء وخوادم الأسماء
🔎 شامل — تقرير موحّد بضغطة واحدة
🐶 ReconDog — أدوات استطلاع متقدمة
📥 سحب الصفحات — حفظ ملفات موقع للتحليل

🔒 للاستخدام المصرّح به فقط.
اختر من الأزرار 👇"""

HUB_TXT = """👑 نصر الرويشان — مركز الخدمات
━━━━━━━━━━━━━━━━
كل خدمات البوت في مكان واحد. اضغط الخدمة ثم أرسل القيمة:

🛰 فحص IP  |  🔌 شركة MAC  |  🌍 معلومات نطاق
🔎 شامل ببصمة نصر الرويشان: يتعرف على المُدخل تلقائياً
🐶 ReconDog  |  📥 سحب صفحة"""

HUB_KB = {"inline_keyboard": [
    [{"text": "🛰 فحص IP", "callback_data": "net_ip"}, {"text": "🔌 شركة MAC", "callback_data": "net_mac"}],
    [{"text": "🌍 معلومات نطاق", "callback_data": "net_domain"}, {"text": "🔎 شامل ببصمة نصر الرويشان", "callback_data": "net_all"}],
    [{"text": "🐶 ReconDog", "callback_data": "btn_dog"}, {"text": "📥 سحب صفحة", "callback_data": "btn_grab"}],
    [{"text": "🛡️ أدوات الحماية", "callback_data": "net_menu_sec"}, {"text": "📞 أدوات الأرقام", "callback_data": "net_menu_num"}],
    [{"text": "⬅️ القائمة الرئيسية", "callback_data": "btn_refresh"}],
]}


async def handle_message(msg: dict):
    if "text" not in msg:
        return
    chat_id = msg["chat"]["id"]
    text = msg["text"].strip()
    if text in ("/start", "/menu"):
        PENDING_MENU_INPUT.pop(chat_id, None)
        PENDING_NET.pop(chat_id, None)
        await send_msg(chat_id, WELCOME_TXT, reply_markup=build_main_menu_keyboard())
        return
    if text == "/cancel" and (chat_id in PENDING_MENU_INPUT or chat_id in PENDING_NET):
        PENDING_MENU_INPUT.pop(chat_id, None)
        PENDING_NET.pop(chat_id, None)
        await send_msg(chat_id, "تم إلغاء الإدخال.", reply_markup=build_main_menu_keyboard())
        return

    if text.startswith("/") and (chat_id in PENDING_MENU_INPUT or chat_id in PENDING_NET):
        PENDING_MENU_INPUT.pop(chat_id, None)
        PENDING_NET.pop(chat_id, None)

    if text.lower().startswith(("/dns", "/whois", "/lookup")):
        _tok = TELEGRAM_API.rsplit("/bot", 1)[-1]
        if await asyncio.to_thread(handle_dns_whois_tg_command, text, msg["chat"]["id"], _tok):
            return

    pending_menu = PENDING_MENU_INPUT.get(chat_id)
    if pending_menu and not text.startswith("/"):
        PENDING_MENU_INPUT.pop(chat_id, None)
        if pending_menu["mode"] == "phone":
            await send_menu_phone_card(chat_id, text, pending_menu["region"])
        elif pending_menu["mode"] == "name":
            await send_menu_name_matches(chat_id, text)
        elif pending_menu["mode"] == "accounts":
            await send_menu_accounts(chat_id, text, pending_menu.get("region", ""))
        elif pending_menu["mode"] == "search_all":
            await send_menu_all_results(chat_id, text)
        elif pending_menu["mode"] == "grab_url":
            await direct_grab_to_bot(chat_id, text.strip(), build_chat_grab_dir(chat_id))
        elif pending_menu["mode"] == "osent":
            query_type = pending_menu["query_type"]
            out = await asyncio.to_thread(osent_cmd.run, f"/osent {query_type} {text.strip()}")
            await send_msg(chat_id, out + "\n\nمصدر النتائج: OSENT المحلي.", reply_markup=_menu_back_keyboard("menu_osent"))
        elif pending_menu["mode"] in ("dns", "whois"):
            result = await asyncio.to_thread(
                _format_dns_whois_for_telegram,
                text.strip(),
                pending_menu["mode"],
            )
            await send_msg(chat_id, result[:3900], reply_markup=_menu_back_keyboard("menu_network"))
        return

    command = text.split(maxsplit=1)[0].split("@", 1)[0] if text else ""
    if command in ("/grab", "/pull"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await send_msg(
                chat_id,
                "الاستخدام:\n<code>/grab https://github.com</code>",
                reply_markup=build_main_menu_keyboard(),
            )
            return
        await direct_grab_to_bot(chat_id, parts[1].strip(), build_chat_grab_dir(chat_id))
        return

    for cmd_prefix, tool_key, usage_text in [
        ("/sqlmap", "sqlmap", "مثال: <code>/sqlmap --version</code>"),
        ("/recondog", "recondog", "مثال: <code>/recondog --help</code>"),
        ("/redhawk", "redhawk", "مثال: <code>/redhawk --help</code>"),
    ]:
        if text == cmd_prefix or text.startswith(cmd_prefix + " "):
            if cmd_prefix in OWNER_ONLY_COMMANDS and not _is_owner_account((msg.get("from") or {}).get("id")):
                await send_msg(chat_id, "هذه الأداة متاحة لمالك البوت فقط.")
                return
            raw_args = text[len(cmd_prefix):].strip()
            if not raw_args:
                await send_msg(chat_id, f"الاستخدام الصحيح:\n{usage_text}")
                return
            try:
                parsed_args = shlex.split(raw_args)
            except ValueError as exc:
                await send_msg(chat_id, f"❌ خطأ في صياغة الوسائط:\n<code>{html.escape(str(exc))}</code>")
                return
            await send_msg(chat_id, f"⏳ جارٍ تشغيل <b>{html.escape(cmd_prefix)}</b>...")
            result_text = await asyncio.to_thread(run_security_tool, tool_key, parsed_args, 120)
            await send_msg(chat_id, f"<pre>{html.escape(result_text)}</pre>")
            return


    if text == "/start":
        await send_msg(
            chat_id,
            f"<b>أهلاً بك يا {html.escape(OWNER_NAME)} في قاعدة بيانات OSINT والأسماء</b>\n\n"
            "• <code>/phone +9677XXXXXXX</code> — فحص الرقم + عرض كل الأسماء المرتبطة به + الروابط\n"
            "• <code>/add الاسم | +9677XXXXXXX | ملاحظة</code> — حفظ أو إضافة اسم جديد على الرقم\n"
            "• <code>/alias +9677XXXXXXX | اسم إضافي</code> — إضافة تسمية أخرى لنفس الرقم\n"
            "• <code>/search كلمة_أو_رقم</code> — بحث شامل يُخرج كل الأسماء المسجلة على الرقم\n"
            "• <code>/name الاسم الكامل</code> — بحث باسم وروابط المصادر المفتوحة",
            reply_markup=build_main_menu_keyboard()
        )
    elif text.startswith("/phone "):
        raw = text.replace("/phone ", "", 1).strip()
        log_query(chat_id, "phone", raw)
        try:
            info = analyze_phone_full(raw, save_lookup=True)
            aliases = get_aliases_for_phone(info["e164"])
            aliases_txt = "، ".join(f"<b>{html.escape(a)}</b>" for a in aliases) if aliases else "لا توجد أسماء محفوظة بعد"
            links = build_osint_links(info["e164"])
            await send_msg(
                chat_id,
                f"📱 <b>تحليل الرقم الكامل:</b>\n"
                f"• الدولي: <code>{info['intl']}</code>\n"
                f"• القياسي: <code>{info['e164']}</code>\n"
                f"• الصلاحية: {'✅ صالح' if info['valid'] else '⚠️ غير مؤكد'}\n"
                f"• الدولة: {info['country']} | النوع: {info['line_type']}\n"
                f"• المشغل: {info['operator']}\n"
                f"• المنطقة الزمنية: {info['timezone']}\n\n"
                f"🏷️ <b>الأسماء المسجلة على الرقم في قاعدتك:</b>\n{aliases_txt}\n\n"
                f"🔗 <b>روابط المصادر المفتوحة:</b>\n{links}",
            )
        except Exception:
            await send_msg(chat_id, "⚠️ صيغة الرقم غير صحيحة. مثال: <code>/phone +967770000000</code>")
    elif text.startswith("/add "):
        parts = [p.strip() for p in text.replace("/add ", "", 1).split("|")]
        if len(parts) < 2:
            await send_msg(chat_id, "استخدم الصيغة: <code>/add الاسم | +9677XXXXXXX | ملاحظة</code>")
            return
        name_val, phone_val = parts[0], parts[1]
        note_val = parts[2] if len(parts) > 2 else ""
        res = upsert_record(name_val, phone_val, note_val, source_label="أمر /add")
        all_names = "، ".join(res["aliases"])
        action_txt = "تمت إضافة الاسم إلى الرقم الموجود" if res["is_update"] else "تم حفظ السجل والاسم"
        await send_msg(
            chat_id,
            f"✅ {action_txt}: <code>{html.escape(res['phone'])}</code>\n"
            f"🏷️ <b>كل الأسماء المسجلة على هذا الرقم:</b> <b>{html.escape(all_names)}</b>",
        )
    elif text.startswith("/alias "):
        parts = [p.strip() for p in text.replace("/alias ", "", 1).split("|")]
        if len(parts) < 2:
            await send_msg(chat_id, "استخدم الصيغة: <code>/alias +9677XXXXXXX | اسم إضافي</code>")
            return
        ph_in, al_in = parts[0], parts[1]
        try:
            ph_key = analyze_phone_full(ph_in, save_lookup=False)["e164"]
        except Exception:
            ph_key = ph_in
        upsert_record(al_in, ph_key, note_val="", source_label="تسمية /alias")
        aliases = "، ".join(get_aliases_for_phone(ph_key))
        await send_msg(
            chat_id,
            f"🏷️ تم ربط الاسم <b>{html.escape(al_in)}</b> بالرقم <code>{html.escape(ph_key)}</code>\n"
            f"📋 <b>جميع الأسماء على الرقم:</b> {html.escape(aliases)}",
        )
    elif text.lower().split(" ")[0] in ("/osent", "/osip", "/osweb", "/osmail", "/osmac"):
        cmd, _, arg = text.partition(" ")
        cmd = cmd.lower()
        arg = arg.strip()
        short = {"/osip": "ip", "/osweb": "website", "/osmail": "email", "/osmac": "mac"}
        if not arg:
            await send_msg(chat_id, "مثال: /osweb github.com أو /osip 8.8.8.8 أو /osmail a@b.com")
            return
        full = "/osent " + arg if cmd == "/osent" else "/osent " + short[cmd] + " " + arg
        out = await asyncio.to_thread(osent_cmd.run, full)
        await send_msg(chat_id, out)
    elif text and not text.startswith("/") and PENDING_NET.get(chat_id):
        import bot_lookups
        kind = PENDING_NET.pop(chat_id)
        if kind in OWNER_ONLY_NETWORK_TOOLS and not _is_owner_account((msg.get("from") or {}).get("id")):
            await send_msg(chat_id, "هذه الأداة متاحة لمالك البوت فقط.")
            return
        import bot_extras
        if kind.startswith("net_os_"):
            out = await asyncio.to_thread(osent_cmd.run, "/osent " + kind[7:] + " " + text.strip())
        else:
            out = await asyncio.to_thread(bot_extras.run_tool, kind, chat_id, text.strip())
        if kind.startswith("net_os_"):
            out += "\n\nمصدر النتائج: OSENT المحلي."
        elif kind in ("net_ip", "net_mac", "net_domain", "net_all"):
            out += "\n\nمصدر النتائج: bot_lookups مع RDAP/DNS/MAC vendors."
        else:
            out += "\n\nمصدر النتائج: bot_extras."
        back_callback = "net_menu_sec" if kind in OWNER_ONLY_NETWORK_TOOLS else "menu_network"
        await send_msg(
            chat_id,
            out,
            reply_markup={"inline_keyboard": [[{"text": "⬅️ رجوع", "callback_data": back_callback}]]},
        )
    elif text.split(" ")[0] in ("/ip", "/mac", "/domain", "/net"):
        import bot_lookups
        cmd, _, arg = text.partition(" ")
        fn = {"/ip": bot_lookups.ip_info, "/mac": bot_lookups.mac_info, "/domain": bot_lookups.domain_info, "/net": bot_lookups.net_all}[cmd]
        out = await asyncio.to_thread(fn, arg.strip())
        await send_msg(chat_id, out)
    elif text.startswith("/acc "):
        parts = [x.strip() for x in text.replace("/acc ", "", 1).split("|")]
        if len(parts) < 3:
            await send_msg(chat_id, "استخدم الصيغة: <code>/acc +9677XXXXXXX | المنصة | الحساب | ملاحظة</code>")
            return
        try:
            ph_key = analyze_phone_full(parts[0], save_lookup=False)["e164"]
        except Exception:
            ph_key = parts[0]
        note = parts[3] if len(parts) > 3 else ""
        added = add_account_for_phone(ph_key, parts[1], parts[2], note)
        accs = get_accounts_for_phone(ph_key)
        lst = "\n".join(f"• {html.escape(a['platform'])}: <code>{html.escape(a['account'])}</code>" for a in accs)
        await send_msg(
            chat_id,
            ("✅ تم الحفظ" if added else "ℹ️ الحساب محفوظ مسبقاً")
            + f" للرقم <code>{html.escape(ph_key)}</code>\n{lst}",
        )
    elif text.startswith("/all "):
        q = text.replace("/all ", "", 1).strip()
        matches = search_all(q, limit=10)
        if not matches:
            await send_msg(chat_id, "لا توجد بيانات مخزنة لهذا الطلب.")
            return
        blocks = []
        for item in matches:
            if item.get("type") == "web_page":
                blocks.append(
                    f"🌐 <b>{html.escape(item['title'])}</b>\n"
                    f"<a href='{html.escape(item['url'], quote=True)}'>{html.escape(item['url'])}</a>\n"
                    f"{html.escape(item['snippet'])}"
                )
            else:
                blocks.append(
                    f"📱 <code>{html.escape(item['phone'])}</code> — "
                    f"{html.escape('، '.join(item['aliases']) or '-')}\n"
                    f"📝 {html.escape(item['notes'])}"
                )
        await send_msg(
            chat_id,
            (f"🗂 <b>نتائج قاعدتك لـ</b> <code>{html.escape(q)}</code>\n\n" + "\n\n".join(blocks))[:3900],
        )
    elif text.startswith("/search "):
        kw = text.replace("/search ", "", 1).strip()
        log_query(chat_id, "search", kw)
        matches = search_all(kw, limit=10)
        if not matches:
            await send_msg(chat_id, "لا توجد نتائج مطابقة في قاعدتك.")
        else:
            blocks = []
            for m in matches:
                if m.get("type") == "web_page":
                    blocks.append(
                        f"🌐 <b>{html.escape(m['title'])}</b>\n"
                        f"<a href='{html.escape(m['url'], quote=True)}'>{html.escape(m['url'])}</a>\n"
                        f"{html.escape(m['snippet'])}"
                    )
                    continue
                names_str = "، ".join(m["aliases"]) if m["aliases"] else "-"
                blocks.append(
                    f"📱 <code>{html.escape(m['phone'])}</code>\n"
                    f"  🏷️ <b>الأسماء المسجلة عليه:</b> <b>{html.escape(names_str)}</b>\n"
                    f"  🌍 {html.escape(m['country'])} | 📡 {html.escape(m['operator'])} ({html.escape(m['line_type'])})\n"
                    f"  📝 ملاحظات: {html.escape(m['notes'])}"
                )
            await send_msg(chat_id, ("📂 <b>نتائج البحث:</b>\n\n" + "\n\n".join(blocks))[:3900])
    elif text.startswith("/name "):
        target_name = text.replace("/name ", "", 1).strip()
        log_query(chat_id, "name", target_name)
        matches = search_all(target_name, limit=8)
        db_section = ""
        if matches:
            lines = []
            for m in matches:
                if m.get("type") == "web_page":
                    lines.append(
                        f"• 🌐 <a href='{html.escape(m['url'], quote=True)}'>{html.escape(m['title'])}</a>: "
                        f"{html.escape(m['snippet'])}"
                    )
                else:
                    lines.append(
                        f"• <code>{html.escape(m['phone'])}</code> ← "
                        f"{' ، '.join(html.escape(a) for a in m['aliases'])}"
                    )
            db_section = "🗂️ <b>مطابقات في قاعدتك:</b>\n" + "\n".join(lines) + "\n\n"
        links = build_osint_links(target_name)
        await send_msg(
            chat_id,
            f"👤 <b>استعلام الاسم:</b> <code>{html.escape(target_name)}</code>\n\n"
            f"{db_section}🔗 <b>روابط المصادر المفتوحة:</b>\n{links}",
        )
    else:
        if not text:
            await send_msg(chat_id, "أرسل رقماً أو اسماً أو أي عبارة للبحث واستخراج المعلومات.", reply_markup=build_action_keyboard())
        elif _is_phone_input(text):
            log_query(chat_id, "auto_phone", text)
            try:
                card_txt, card_kb = build_full_phone_card(text)
                await send_msg(chat_id, card_txt, reply_markup=card_kb)
            except Exception:
                await send_msg(chat_id, format_unified_search_report(text), reply_markup=build_action_keyboard(query_val=text))
        else:
            log_query(chat_id, "auto_search", text)
            await send_msg(chat_id, format_unified_search_report(text), reply_markup=build_action_keyboard(query_val=text))

def _norm_digits(val: str) -> str:
    return "".join(ch for ch in str(val or "") if ch.isdigit())

def _is_phone_input(val: str) -> bool:
    s = (val or "").strip()
    d = _norm_digits(s)
    return len(d) >= 7 and len(s) <= 25 and re.fullmatch(r"[+\d\s\-().]+", s) is not None

def _all_records_search(query_str: str) -> dict:
    """يبحث في كل مخازن osint_bot.db (records, phone_names, accounts, phone_lookups)."""
    q = (query_str or "").strip()
    q_low = q.lower()
    q_digits = _norm_digits(q)
    out = {
        "phones": set(),
        "names": [],
        "accounts": [],
        "records": [],
        "lookups": [],
        "web_pages": [],
    }
    seen_names = set()
    seen_accs = set()
    seen_recs = set()
    seen_lks = set()

    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]

        def match_row(row_dict: dict) -> bool:
            for _, v in row_dict.items():
                if v is None:
                    continue
                sv = str(v)
                if q_low and q_low in sv.lower():
                    return True
                if len(q_digits) >= 5:
                    vd = _norm_digits(sv)
                    if vd and (q_digits in vd or vd in q_digits):
                        return True
            return False

        if "records" in tables:
            for r in cur.execute("SELECT * FROM records").fetchall():
                d = dict(r)
                if match_row(d):
                    ph = (d.get("phone") or d.get("phone_e164") or d.get("e164") or "").strip()
                    nm = (d.get("name") or d.get("full_name") or d.get("alias") or "").strip()
                    nt = (d.get("note") or d.get("notes") or d.get("details") or "").strip()
                    if ph:
                        out["phones"].add(ph)
                    key = (ph, nm, nt)
                    if key not in seen_recs and (ph or nm or nt):
                        seen_recs.add(key)
                        out["records"].append({"phone": ph, "name": nm, "note": nt})

        if "phone_names" in tables:
            for r in cur.execute("SELECT * FROM phone_names").fetchall():
                d = dict(r)
                if match_row(d):
                    ph = (d.get("phone") or d.get("phone_e164") or d.get("e164") or "").strip()
                    nm = (d.get("alias_name") or d.get("name") or d.get("alias") or "").strip()
                    src_lbl = (d.get("source_label") or d.get("source") or d.get("confidence") or "").strip()
                    if ph:
                        out["phones"].add(ph)
                    key = (ph, nm, src_lbl)
                    if key not in seen_names and (nm or ph):
                        seen_names.add(key)
                        out["names"].append({"phone": ph, "name": nm, "source": src_lbl})

        if "phone_accounts" in tables:
            for r in cur.execute("SELECT * FROM phone_accounts").fetchall():
                d = dict(r)
                if match_row(d):
                    ph = (d.get("phone") or d.get("phone_e164") or d.get("e164") or "").strip()
                    plat = (d.get("platform") or d.get("service") or d.get("network") or "حساب").strip()
                    acc = (d.get("account") or d.get("handle") or d.get("username") or d.get("value") or d.get("url") or "").strip()
                    nt = (d.get("note") or d.get("label") or "").strip()
                    if ph:
                        out["phones"].add(ph)
                    key = (ph, plat, acc, nt)
                    if key not in seen_accs and (acc or ph):
                        seen_accs.add(key)
                        out["accounts"].append({"phone": ph, "platform": plat, "account": acc, "note": nt})

        if "phone_lookups" in tables:
            for r in cur.execute("SELECT * FROM phone_lookups").fetchall():
                d = dict(r)
                if match_row(d):
                    ph = (d.get("e164") or d.get("phone") or d.get("phone_e164") or "").strip()
                    info_txt = " / ".join(
                        str(value) for value in (d.get("country_name"), d.get("carrier_name")) if value
                    )
                    if ph:
                        out["phones"].add(ph)
                    key = (ph, info_txt)
                    if key not in seen_lks and (ph or info_txt):
                        seen_lks.add(key)
                        out["lookups"].append({"phone": ph, "info": info_txt})

        if "web_pages" in tables:
            for r in cur.execute("SELECT url, title, content FROM web_pages ORDER BY id DESC").fetchall():
                d = dict(r)
                if match_row(d):
                    content = d.get("content") or ""
                    match_at = content.casefold().find(q.casefold())
                    if match_at < 0:
                        match_at = 0
                    start = max(0, match_at - 100)
                    end = min(len(content), match_at + max(len(q), 1) + 140)
                    snippet = content[start:end]
                    if start:
                        snippet = "…" + snippet
                    if end < len(content):
                        snippet += "…"
                    out["web_pages"].append({
                        "url": d.get("url") or "",
                        "title": d.get("title") or d.get("url") or "",
                        "snippet": snippet,
                    })

        conn.close()
    except Exception as exc:
        print("خطأ أثناء البحث في مخازن قاعدة البيانات:", exc)
        if conn:
            conn.close()
    return out

def format_unified_search_report(query_str: str) -> str:
    """ينسّق تقريراً شاملاً ومرتباً من كل المخازن لأي اسم أو رقم أو كلمة."""
    data = _all_records_search(query_str)
    q_esc = html.escape(query_str.strip())
    total_hits = (
        len(data["phones"]) + len(data["names"]) + len(data["accounts"])
        + len(data["records"]) + len(data["lookups"]) + len(data["web_pages"])
    )
    if total_hits == 0:
        return (
            f"🔎 <b>نتيجة البحث عن:</b> <code>{q_esc}</code>\n"
            "• لا توجد سجلات محفوظة مطابقة في مخازن قاعدة البيانات حالياً.\n"
            "• جرّب كتابة رقم بصيغة دولية أو اسماً آخر، أو أضف معلومة جديدة."
        )
    parts = [f"📂 <b>تقرير شامل من كل المخازن لـ:</b> <code>{q_esc}</code>"]
    if data["phones"]:
        ph_list = "، ".join(f"<code>{html.escape(ph)}</code>" for ph in sorted(data["phones"]))
        parts.append(f"📞 <b>الأرقام المرتبطة:</b> {ph_list}")
    if data["names"]:
        n_lines = []
        for item in data["names"][:15]:
            nm = html.escape(item["name"]) if item.get("name") else "—"
            ph = f" (<code>{html.escape(item['phone'])}</code>)" if item.get("phone") else ""
            sc = f" — <i>{html.escape(item['source'])}</i>" if item.get("source") else ""
            n_lines.append(f"• <b>{nm}</b>{ph}{sc}")
        parts.append("🏷️ <b>الأسماء والتسميات:</b>\n" + "\n".join(n_lines))
    if data["accounts"]:
        a_lines = []
        for item in data["accounts"][:15]:
            pl = html.escape(item.get("platform") or "حساب")
            ac = html.escape(item["account"]) if item.get("account") else "—"
            ph = f" [<code>{html.escape(item['phone'])}</code>]" if item.get("phone") else ""
            nt = f" — <i>{html.escape(item['note'])}</i>" if item.get("note") else ""
            a_lines.append(f"• <b>{pl}</b>: <code>{ac}</code>{ph}{nt}")
        parts.append("🌐 <b>الحسابات المرتبطة:</b>\n" + "\n".join(a_lines))
    if data["records"]:
        r_lines = []
        for item in data["records"][:15]:
            nm = f"<b>{html.escape(item['name'])}</b>" if item.get("name") else ""
            ph = f"<code>{html.escape(item['phone'])}</code>" if item.get("phone") else ""
            nt = f" — {html.escape(item['note'])}" if item.get("note") else ""
            sep = " | " if (nm and ph) else ""
            r_lines.append(f"• {nm}{sep}{ph}{nt}")
        parts.append("📝 <b>السجلات والملاحظات:</b>\n" + "\n".join(r_lines))
    if data["web_pages"]:
        page_lines = []
        for item in data["web_pages"][:10]:
            page_lines.append(
                f"• <a href='{html.escape(item['url'], quote=True)}'>{html.escape(item['title'])}</a>\n"
                f"  {html.escape(item['snippet'])}"
            )
        parts.append("🌐 <b>الصفحات المسحوبة:</b>\n" + "\n".join(page_lines))
    return "\n\n".join(parts)

def build_action_keyboard(query_val: str = "", phone_e164: str = "") -> dict:
    """أزرار تفاعلية مرتبة للبحث بالاسم أو بالرقم أو فتح المصادر."""
    rows = [
        [
            {"text": "📞 بحث برقم", "callback_data": "ask_phone"},
            {"text": "👤 بحث باسم", "callback_data": "ask_name"},
        ],
        [
            {"text": "📊 الإحصائيات", "callback_data": "cmd_stats"},
            {"text": "🏠 القائمة الرئيسية", "callback_data": "cmd_start"},
        ],
    ]
    if phone_e164:
        q_enc = re.sub(r"[^+0-9]", "", phone_e164)
        rows.insert(0, [
            {"text": "🌐 Google", "url": f"https://www.google.com/search?q=%22{q_enc}%22"},
            {"text": "💬 Telegram", "url": f"https://t.me/s/{q_enc.lstrip('+')}"},
        ])
    elif query_val:
        from urllib.parse import quote
        rows.insert(0, [
            {"text": "🌐 بحث Google بالاسم/النص", "url": f"https://www.google.com/search?q={quote(query_val)}"},
        ])
    return {"inline_keyboard": rows}


def build_phone_links(info) -> str:
    from urllib.parse import quote
    e164 = (info.get("e164") if isinstance(info, dict) else str(info)) or ""
    e164 = str(e164).strip()
    digits = "".join(ch for ch in e164 if ch.isdigit())
    if not digits:
        return "لا توجد روابط"
    q = quote(e164)
    items = [
        ("واتساب", f"https://wa.me/{digits}"),
        ("تيليجرام", f"https://t.me/+{digits}"),
        ("Google", f"https://www.google.com/search?q={q}"),
        ("Truecaller", f"https://www.truecaller.com/search/ye/{digits}"),
        ("Sync.me", f"https://sync.me/search/?number={digits}"),
    ]
    return "\n".join(f'• <a href="{u}">{n}</a>' for n, u in items)


def _ensure_accounts_table(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS phone_accounts ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL, "
        "platform TEXT NOT NULL, account TEXT NOT NULL, note TEXT DEFAULT '', "
        "created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(phone, platform, account))"
    )


def get_accounts_for_phone(phone_key: str) -> list[dict]:
    if not phone_key:
        return []
    with sqlite3.connect(DB_PATH) as conn:
        _ensure_accounts_table(conn)
        rows = conn.execute(
            "SELECT platform, account, note FROM phone_accounts WHERE phone = ? ORDER BY id ASC",
            (phone_key.strip(),),
        ).fetchall()
    return [{"platform": r[0], "account": r[1], "note": r[2] or ""} for r in rows]


def add_account_for_phone(phone_key: str, platform: str, account: str, note: str = "") -> bool:
    if not (phone_key and platform and account):
        return False
    with sqlite3.connect(DB_PATH) as conn:
        _ensure_accounts_table(conn)
        cur = conn.execute(
            "INSERT OR IGNORE INTO phone_accounts (phone, platform, account, note) VALUES (?, ?, ?, ?)",
            (phone_key.strip(), platform.strip(), account.strip(), note.strip()),
        )
        return cur.rowcount > 0


def build_full_phone_card(raw_val: str):
    info = analyze_phone_full(raw_val, save_lookup=True)
    e164 = info.get("e164") or raw_val.strip()
    aliases = get_aliases_for_phone(e164) if "get_aliases_for_phone" in globals() else []
    aliases_txt = "، ".join(f"<b>{html.escape(a)}</b>" for a in aliases) if aliases else "لا توجد أسماء محفوظة بعد"

    accs = get_accounts_for_phone(e164) if "get_accounts_for_phone" in globals() else []
    if accs:
        accs_txt = "\n".join(
            f"• <b>{html.escape(a['platform'])}</b>: <code>{html.escape(a['account'])}</code>"
            + (f" — <i>{html.escape(a['note'])}</i>" if a.get("note") else "")
            for a in accs
        )
    else:
        accs_txt = "لا توجد حسابات مرتبطة بعد"

    extra = format_unified_search_report(e164)
    links = build_phone_links(info) if "build_phone_links" in globals() else ""

    msg = (
        f"📞 <b>ملف الرقم الشامل:</b> <code>{html.escape(e164)}</code>\n"
        f"• الدولة: {html.escape(str(info.get('country', '')))} | المشغل: {html.escape(str(info.get('carrier', '')))}\n"
        f"• النوع: {html.escape(str(info.get('line_type', '')))} | المنطقة: {html.escape(str(info.get('timezone', '')))}\n\n"
        f"🏷️ <b>الأسماء المسجلة:</b>\n{aliases_txt}\n\n"
        f"🌐 <b>الحسابات المرتبطة:</b>\n{accs_txt}\n\n"
        f"{extra}\n\n"
        f"🔗 <b>روابط المصادر المفتوحة:</b>\n{links}"
    )
    kb = build_action_keyboard(query_val=e164, phone_e164=e164)
    return msg, kb


if 'DB_PATH' not in globals():
    DB_PATH = str(Path(__file__).resolve().parent / "bot_data.db")
EXPORT_DIR = Path(DB_PATH).resolve().parent / "exports"

def _ensure_export_dir():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)

def quick_link_name(phone_val: str, name_val: str, note_val: str = "ربط سريع") -> str:
    """يربط اسماً برقم في الجداول المتاحة بدون تكرار مزعج."""
    ph = (phone_val or "").strip()
    nm = (name_val or "").strip()
    if not ph or not nm:
        return "⚠️ الصيغة: <code>الرقم | الاسم | ملاحظة</code>"
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        if "phone_names" in tables:
            cols = [r[1] for r in cur.execute("PRAGMA table_info(phone_names)").fetchall()]
            ph_c = next((c for c in ["phone", "phone_e164", "e164"] if c in cols), None)
            nm_c = next((c for c in ["name", "alias"] if c in cols), None)
            nt_c = next((c for c in ["source", "note", "notes"] if c in cols), None)
            if ph_c and nm_c:
                if nt_c:
                    cur.execute(f"INSERT INTO phone_names ({ph_c}, {nm_c}, {nt_c}) VALUES (?, ?, ?)", (ph, nm, note_val))
                else:
                    cur.execute(f"INSERT INTO phone_names ({ph_c}, {nm_c}) VALUES (?, ?)", (ph, nm))
        if "records" in tables:
            rcols = [r[1] for r in cur.execute("PRAGMA table_info(records)").fetchall()]
            ph_c = next((c for c in ["phone", "phone_e164", "e164"] if c in rcols), None)
            nm_c = next((c for c in ["name", "full_name", "alias"] if c in rcols), None)
            nt_c = next((c for c in ["note", "notes", "details"] if c in rcols), None)
            if ph_c and nm_c:
                if nt_c:
                    cur.execute(f"INSERT INTO records ({ph_c}, {nm_c}, {nt_c}) VALUES (?, ?, ?)", (ph, nm, note_val))
                else:
                    cur.execute(f"INSERT INTO records ({ph_c}, {nm_c}) VALUES (?, ?)", (ph, nm))
        conn.commit()
        conn.close()
        return f"✅ تم ربط الاسم <b>{html.escape(nm)}</b> بالرقم <code>{html.escape(ph)}</code> بنجاح."
    except Exception as e:
        return f"⚠️ تعذر حفظ الربط: <code>{html.escape(str(e))}</code>"

def quick_link_account(phone_val: str, platform_val: str, account_val: str, note_val: str = "ربط سريع") -> str:
    """يربط حساباً ومنصة برقم في جدول accounts."""
    ph = (phone_val or "").strip()
    pl = (platform_val or "حساب").strip()
    ac = (account_val or "").strip()
    if not ph or not ac:
        return "⚠️ الصيغة: <code>الرقم | المنصة | الحساب_أو_الرابط</code>"
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        if "accounts" in tables:
            cols = [r[1] for r in cur.execute("PRAGMA table_info(accounts)").fetchall()]
            ph_c = next((c for c in ["phone", "phone_e164", "e164"] if c in cols), None)
            pl_c = next((c for c in ["platform", "service", "network", "site"] if c in cols), None)
            ac_c = next((c for c in ["handle", "username", "account", "value", "url", "link"] if c in cols), None)
            nt_c = next((c for c in ["note", "notes", "label"] if c in cols), None)
            if ph_c and ac_c:
                ins_cols = [ph_c, ac_c]
                ins_vals = [ph, ac]
                if pl_c:
                    ins_cols.append(pl_c)
                    ins_vals.append(pl)
                if nt_c:
                    ins_cols.append(nt_c)
                    ins_vals.append(note_val)
                qmarks = ",".join("?" for _ in ins_vals)
                cur.execute(f"INSERT INTO accounts ({','.join(ins_cols)}) VALUES ({qmarks})", tuple(ins_vals))
        conn.commit()
        conn.close()
        return f"✅ تم ربط حساب <b>{html.escape(pl)}</b> (<code>{html.escape(ac)}</code>) بالرقم <code>{html.escape(ph)}</code>."
    except Exception as e:
        return f"⚠️ تعذر ربط الحساب: <code>{html.escape(str(e))}</code>"

def export_database_file(fmt: str = "json", query_filter: str = "") -> str:
    """يصدّر سجلات قاعدة البيانات إلى ملف JSON أو CSV في مجلد exports."""
    _ensure_export_dir()
    fmt_clean = (fmt or "json").strip().lower()
    if fmt_clean not in ("json", "csv"):
        fmt_clean = "json"

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {}
    flat_rows = []

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for t in tables:
            if t == "sqlite_sequence":
                continue
            rows = [dict(r) for r in cur.execute(f"SELECT * FROM {t}").fetchall()]
            if query_filter:
                qf = query_filter.lower()
                rows = [r for r in rows if qf in json.dumps(r, ensure_ascii=False).lower()]
            payload[t] = rows
            for r in rows:
                item = {"table": t}
                item.update(r)
                flat_rows.append(item)
        conn.close()
    except Exception as e:
        return f"⚠️ خطأ أثناء التصدير: <code>{html.escape(str(e))}</code>"

    out_path = EXPORT_DIR / f"osint_export_{stamp}.{fmt_clean}"
    if fmt_clean == "json":
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        all_keys = ["table"]
        for r in flat_rows:
            for k in r.keys():
                if k not in all_keys:
                    all_keys.append(k)
        with out_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=all_keys)
            writer.writeheader()
            writer.writerows(flat_rows)

    return (
        f"📦 <b>تم التصدير بنجاح ({fmt_clean.upper()})</b>\n"
        f"• عدد الصفوف المصدّرة: <b>{len(flat_rows)}</b>\n"
        f"• مسار الملف: <code>{html.escape(str(out_path))}</code>"
    )

def build_tellwhoo_menu(query_val: str = "", phone_e164: str = "") -> dict:
    """أزرار مرتبة ومنظمة للبحث والربط والتصدير والمصادر."""
    rows = [
        [
            {"text": "📞 بحث برقم", "callback_data": "act_find_phone"},
            {"text": "👤 بحث باسم", "callback_data": "act_find_name"},
        ],
        [
            {"text": "🔗 ربط اسم برقم", "callback_data": "act_link_name"},
            {"text": "🌐 ربط حساب برقم", "callback_data": "act_link_acc"},
        ],
        [
            {"text": "📄 تصدير JSON", "callback_data": "act_exp_json"},
            {"text": "📊 تصدير CSV", "callback_data": "act_exp_csv"},
        ],
        [
            {"text": "📈 الإحصائيات", "callback_data": "act_stats"},
            {"text": "🏠 الرئيسية", "callback_data": "act_home"},
        ],
    ]
    if phone_e164:
        clean_num = "".join(ch for ch in phone_e164 if ch.isdigit())
        rows.insert(0, [
            {"text": "🌐 Google", "url": f"https://www.google.com/search?q=%22%2B{clean_num}%22"},
            {"text": "💬 Telegram", "url": f"https://t.me/s/{clean_num}"},
        ])
    elif query_val:
        from urllib.parse import quote
        rows.insert(0, [
            {"text": "🌐 بحث Google", "url": f"https://www.google.com/search?q={quote(query_val)}"},
        ])
    return {"inline_keyboard": rows}


async def send_doc(chat_id, file_path, caption=""):
    fp = Path(file_path)
    if not fp.exists() or not fp.is_file():
        await send_msg(chat_id, "⚠️ ملف التصدير غير موجود لإرساله.")
        return False
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            with fp.open("rb") as f:
                files = {"document": (fp.name, f, "application/octet-stream")}
                data = {"chat_id": str(chat_id)}
                if caption:
                    data["caption"] = caption[:1024]
                    data["parse_mode"] = "HTML"
                resp = await client.post(f"{API_URL}/sendDocument", data=data, files=files)
                return resp.status_code == 200
    except Exception as e:
        await send_msg(chat_id, f"⚠️ تعذر إرسال الملف في تيليجرام: <code>{html.escape(str(e))}</code>")
        return False

async def export_and_send_file(chat_id, fmt: str = "json", query_filter: str = ""):
    info_msg = export_database_file(fmt, query_filter)
    m = re.search(r"<code>([^<]+)</code>", info_msg)
    out_file = m.group(1) if m else ""
    if out_file and Path(out_file).exists():
        sent = await send_doc(chat_id, out_file, caption=info_msg)
        if sent:
            await send_msg(chat_id, "⬇️ تم إرسال ملف التصدير أعلاه.", reply_markup=build_tellwhoo_menu(query_val=query_filter))
            return
    await send_msg(chat_id, info_msg, reply_markup=build_tellwhoo_menu(query_val=query_filter))


def build_tellwhoo_menu(target_query: str = "", target_phone: str = "") -> dict:
    """لوحة أزرار بأسلوب بوتات كشف الأرقام والأسماء السريعة."""
    rows = [
        [
            {"text": "🔎 بحث برقم / اسم", "callback_data": "act_find_phone"},
            {"text": "👤 بحث باسم", "callback_data": "act_find_name"},
        ],
        [
            {"text": "➕ ربط اسم برقم", "callback_data": "act_link_name"},
            {"text": "🔗 ربط حساب برقم", "callback_data": "act_link_acc"},
        ],
        [
            {"text": "📊 الإحصائيات", "callback_data": "act_stats"},
            {"text": "📤 تصدير JSON", "callback_data": "act_exp_json"},
            {"text": "📑 تصدير CSV", "callback_data": "act_exp_csv"},
        ],
        [
            {"text": "🏠 الرئيسية", "callback_data": "act_home"},
        ],
    ]
    if target_phone:
        digits_only = "".join(ch for ch in str(target_phone) if ch.isdigit())
        rows.insert(0, [
            {"text": "🌐 بحث Google", "url": f"https://www.google.com/search?q=%22%2B{digits_only}%22"},
            {"text": "✈️ Telegram", "url": f"https://t.me/s/{digits_only}"},
        ])
    elif target_query:
        from urllib.parse import quote
        rows.insert(0, [
            {"text": "🌐 بحث سريع في Google", "url": f"https://www.google.com/search?q={quote(str(target_query))}"},
        ])
    return {"inline_keyboard": rows}

def render_tellwhoo_card(raw_query: str) -> tuple[str, dict]:
    """يخرج بطاقة منسقة وشاملة من كل المخازن مع أزرار الإجراءات السريعة."""
    q = (raw_query or "").strip()
    is_num = "_is_phone_input" in globals() and _is_phone_input(q)
    report_body = format_unified_search_report(q) if "format_unified_search_report" in globals() else html.escape(q)
    if is_num and "analyze_phone_full" in globals():
        try:
            info = analyze_phone_full(q, save_lookup=True)
            e164 = info.get("e164") or q
            header = (
                f"📡 <b>بطاقة كشف الرقم</b>\n"
                f"▫️ <b>الرقم:</b> <code>{html.escape(str(e164))}</code>\n"
                f"▫️ <b>الدولة:</b> {html.escape(str(info.get('country') or '—'))} | <b>النوع:</b> {html.escape(str(info.get('line_type') or '—'))}\n"
                f"▫️ <b>المشغل:</b> {html.escape(str(info.get('carrier') or '—'))} | <b>التوقيت:</b> {html.escape(str(info.get('timezone') or '—'))}"
            )
            full_msg = f"{header}\n\n{report_body}"
            return full_msg, build_tellwhoo_menu(target_query=e164, target_phone=e164)
        except Exception:
            pass
    header = f"🧭 <b>بطاقة الاستعلام والربط</b>\n▫️ <b>المطلوب:</b> <code>{html.escape(q)}</code>"
    full_msg = f"{header}\n\n{report_body}"
    return full_msg, build_tellwhoo_menu(target_query=q)

def _count_unique_phones(cur) -> int:
    phones = set()
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    for t in ("records", "phone_names", "phone_accounts", "phone_lookups"):
        if t not in tables:
            continue
        cols = [r[1] for r in cur.execute(f"PRAGMA table_info({t})").fetchall()]
        ph_cols = [c for c in ("phone", "phone_e164", "e164") if c in cols]
        for pc in ph_cols:
            for row in cur.execute(f"SELECT {pc} FROM {t} WHERE {pc} IS NOT NULL AND TRIM({pc}) != ''").fetchall():
                phones.add(str(row[0]).strip())
    return len(phones)

def _safe_table_count(cur, table_name: str) -> int:
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if table_name not in tables:
        return 0
    row = cur.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
    return int(row[0]) if row else 0

def build_stats_report() -> str:
    """يبني رسالة إحصائيات منظمة لعدد الأرقام والأسماء والحسابات والسجلات."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        phones_cnt = _count_unique_phones(cur)
        names_cnt = _safe_table_count(cur, "phone_names")
        accs_cnt = _safe_table_count(cur, "phone_accounts")
        recs_cnt = _safe_table_count(cur, "records")
        lookups_cnt = _safe_table_count(cur, "phone_lookups")
        pages_cnt = _safe_table_count(cur, "web_pages")
        conn.close()
    except Exception as e:
        return f"⚠️ تعذر قراءة إحصائيات قاعدة البيانات: <code>{html.escape(str(e))}</code>"

    return (
        "📊 <b>إحصائيات مخازن قاعدة البيانات</b>\n"
        f"▫️ <b>الأرقام الفريدة:</b> <code>{phones_cnt}</code> — المصدر: records/phone_names/phone_accounts/phone_lookups\n"
        f"▫️ <b>الأسماء والتسميات:</b> <code>{names_cnt}</code> — المصدر: phone_names\n"
        f"▫️ <b>الحسابات المرتبطة:</b> <code>{accs_cnt}</code> — المصدر: phone_accounts\n"
        f"▫️ <b>السجلات والملاحظات:</b> <code>{recs_cnt}</code> — المصدر: records\n"
        f"▫️ <b>عمليات الفحص المحفوظة:</b> <code>{lookups_cnt}</code> — المصدر: phone_lookups\n"
        f"▫️ <b>الصفحات المسحوبة:</b> <code>{pages_cnt}</code> — المصدر: web_pages"
    )


def run_nmap_scan(target_host: str) -> str:
    host = (target_host or "").strip()
    if not re.match(r"^[a-zA-Z0-9.-]+$", host) or len(host) > 100:
        return "⚠️ صيغة الهدف غير صالحة. أرسل نطاقاً أو IP فقط (مثال: <code>scanme.nmap.org</code>)."
    try:
        res = subprocess.run(
            ["nmap", "-F", host],
            capture_output=True,
            text=True,
            timeout=45,
        )
        out = (res.stdout or res.stderr or "").strip()
        if not out:
            return "⚠️ لم يُرجع nmap أي مخرجات."
        return f"🛰 <b>نتيجة فحص Nmap لـ</b> <code>{html.escape(host)}</code>:\n<pre>{html.escape(out[:3500])}</pre>"
    except FileNotFoundError:
        return "⚠️ أداة <code>nmap</code> غير مثبتة. ثبّتها أولاً عبر: <code>pkg install nmap</code>"
    except subprocess.TimeoutExpired:
        return "⏳ انتهى وقت الفحص (45 ثانية). جرب هدفاً أسرع."
    except Exception as exc:
        return f"⚠️ خطأ أثناء الفحص: <code>{html.escape(str(exc))}</code>"

HOME_ROOT = Path.home()


MAX_PAGE_SIZE = 2 * 1024 * 1024


def _validate_public_http_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise ValueError("يُسمح فقط بروابط HTTP وHTTPS ذات مضيف صالح.")
    if parsed.username or parsed.password:
        raise ValueError("بيانات الدخول المضمنة في الرابط غير مسموح بها.")

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith(".localhost") or hostname.endswith(".local"):
        raise ValueError("العناوين المحلية غير مسموح بها.")

    try:
        addresses = {ipaddress.ip_address(hostname)}
    except ValueError:
        try:
            addresses = {
                ipaddress.ip_address(result[4][0].split("%", 1)[0])
                for result in socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            }
        except (OSError, ValueError) as exc:
            raise ValueError("تعذر التحقق من عنوان المضيف.") from exc

    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("العناوين المحلية أو الخاصة غير مسموح بها.")


def _download_public_url(url: str, headers: dict, max_bytes: int) -> tuple[str, bytes, str]:
    current_url = url
    for _ in range(6):
        _validate_public_http_url(current_url)
        response = requests.get(
            current_url,
            headers=headers,
            timeout=(5, 10),
            stream=True,
            allow_redirects=False,
        )
        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise ValueError("إعادة التوجيه لا تحتوي على وجهة.")
            current_url = requests.compat.urljoin(current_url, location)
            continue

        try:
            response.raise_for_status()
            declared_size = response.headers.get("Content-Length")
            if declared_size and int(declared_size) > max_bytes:
                raise ValueError("حجم الصفحة يتجاوز الحد المسموح.")
            body = bytearray()
            for chunk in response.iter_content(chunk_size=64 * 1024):
                body.extend(chunk)
                if len(body) > max_bytes:
                    raise ValueError("حجم الصفحة يتجاوز الحد المسموح.")
            return current_url, bytes(body), response.encoding or "utf-8"
        finally:
            response.close()

    raise ValueError("تجاوز الرابط الحد الأقصى لإعادة التوجيه.")


class _VisiblePageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.text_parts = []
        self.in_title = False
        self.hidden_tags = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden_tags.append(tag)
        elif tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in self.hidden_tags:
            self.hidden_tags.remove(tag)

    def handle_data(self, data):
        if self.hidden_tags:
            return
        text = " ".join(data.split())
        if text:
            self.text_parts.append(text)
            if self.in_title:
                self.title_parts.append(text)


def _extract_page_text(html_text: str) -> tuple[str, str]:
    parser = _VisiblePageText()
    parser.feed(html_text)
    title = " ".join(parser.title_parts)
    content = " ".join(parser.text_parts)
    return title, content


def _save_web_page(chat_id: int, url: str, index_path: str) -> None:
    with open(index_path, "r", encoding="utf-8", errors="replace") as page_file:
        title, content = _extract_page_text(page_file.read())
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO web_pages (chat_id, url, title, content, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(chat_id, url) DO UPDATE SET
                title = excluded.title,
                content = excluded.content,
                created_at = excluded.created_at
            """,
            (chat_id, url, title, content, now_utc()),
        )


def grab_webpage_files(url: str, out_dir: str) -> list[str]:
    """سحب صفحة الويب والملفات المرتبطة بها وحفظها داخل مجلد خاص بالمحادثة."""
    os.makedirs(out_dir, exist_ok=True)
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36"
    }
    final_url, page_body, encoding = _download_public_url(url, headers, MAX_PAGE_SIZE)
    page_text = page_body.decode(encoding, errors="replace")

    saved: list[str] = []
    index_path = os.path.join(out_dir, "index.html")
    with open(index_path, "w", encoding="utf-8", errors="replace") as f:
        f.write(page_text)
    saved.append(index_path)

    asset_links = set(re.findall(r"""(?:href|src)=["']([^"']+?\.(?:css|js))(?:\?[^"']*)?["']""", page_text, flags=re.I))
    for idx, link in enumerate(sorted(asset_links)[:10], start=1):
        full_link = requests.compat.urljoin(final_url, link)
        try:
            asset_url, asset_body, _ = _download_public_url(full_link, headers, MAX_PAGE_SIZE)
            if asset_body:
                base_name = os.path.basename(requests.compat.urlparse(asset_url).path) or f"asset_{idx}.txt"
                safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
                asset_path = os.path.join(out_dir, f"{idx}_{safe_name}")
                with open(asset_path, "wb") as af:
                    af.write(asset_body)
                saved.append(asset_path)
        except Exception:
            continue
    return saved


def build_chat_grab_dir(chat_id: int | str, base_dir: str = "./theagent") -> str:
    """إرجاع مجلد سحب مستقل لكل chat_id لمنع تداخل ملفات المحادثات."""
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(chat_id))
    return os.path.join(base_dir, f"chat_{safe_id}")


def build_main_menu_keyboard() -> dict:
    """القائمة الرئيسية مع قسم الأرقام والأسماء."""
    return {
        "inline_keyboard": [
            [{"text": "📞 الأرقام والأسماء", "callback_data": "menu_people"}],
            [{"text": "🔎 البحث وسحب الصفحات", "callback_data": "menu_search"}],
            [{"text": "🌐 تحليل الشبكة", "callback_data": "menu_network"}],
            [{"text": "🔎 OSENT وReconDog", "callback_data": "menu_osent"}],
            [{"text": "📊 الإحصائيات والتصدير", "callback_data": "menu_stats"}],
        ]
    }


def _phone_region_options() -> list[tuple[str, int, str]]:
    options = []
    for region in sorted(phonenumbers.SUPPORTED_REGIONS):
        country_code = phonenumbers.country_code_for_region(region)
        if not country_code:
            continue
        sample = (
            phonenumbers.example_number_for_type(region, phonenumbers.PhoneNumberType.MOBILE)
            or phonenumbers.example_number_for_type(region, phonenumbers.PhoneNumberType.FIXED_LINE)
        )
        country_name = geocoder.country_name_for_number(sample, "ar") if sample else ""
        country_name = country_name or region
        options.append((region, country_code, country_name))
    return options


def _phone_regions_keyboard(page: int = 0) -> dict:
    options = _phone_region_options()
    page_size = 10
    start = page * page_size
    rows = []
    for index in range(start, min(start + page_size, len(options)), 2):
        row = []
        for region, calling_code, country_name in options[index:index + 2]:
            label = f"{country_name} (+{calling_code})"
            row.append({
                "text": label[:60],
                "callback_data": f"menu_region:{region}:{page}",
            })
        rows.append(row)
    navigation = []
    if page > 0:
        navigation.append({"text": "⬅️ السابق", "callback_data": f"menu_regions:{page - 1}"})
    if start + page_size < len(options):
        navigation.append({"text": "التالي ➡️", "callback_data": f"menu_regions:{page + 1}"})
    if navigation:
        rows.append(navigation)
    rows.append([{"text": "⬅️ رجوع للأرقام والأسماء", "callback_data": "menu_people"}])
    return {"inline_keyboard": rows}


def _menu_back_keyboard(section: str = "menu_people") -> dict:
    return {"inline_keyboard": [[{"text": "⬅️ رجوع", "callback_data": section}]]}


def _log_source_error(source: str, exc: Exception) -> None:
    print(f"تعذر الحصول على نتيجة من المصدر {source} ({type(exc).__name__}).")
    traceback.print_tb(exc.__traceback__)


def _source_matches(query: str, *values) -> bool:
    query = (query or "").strip().casefold()
    if not query:
        return False
    digits = _norm_digits(query)
    for value in values:
        text = str(value or "")
        if query in text.casefold():
            return True
        value_digits = _norm_digits(text)
        if len(digits) >= 5 and value_digits and digits in value_digits:
            return True
    return False


def _source_phone_names(query: str) -> list[dict]:
    try:
        with sqlite3.connect(DB_PATH) as conn:
            rows = conn.execute("SELECT phone, alias_name, source_label FROM phone_names").fetchall()
        return [
            {"phone": phone, "name": name, "label": source_label or ""}
            for phone, name, source_label in rows
            if _source_matches(query, phone, name, source_label)
        ]
    except Exception as exc:
        _log_source_error("phone_names", exc)
        return []


def _source_phone_accounts(query: str) -> list[dict]:
    try:
        with sqlite3.connect(DB_PATH) as conn:
            rows = conn.execute(
                "SELECT phone, platform, account, note FROM phone_accounts"
            ).fetchall()
        return [
            {"phone": phone, "platform": platform, "account": account, "note": note or ""}
            for phone, platform, account, note in rows
            if _source_matches(query, phone, platform, account, note)
        ]
    except Exception as exc:
        _log_source_error("phone_accounts", exc)
        return []


def _source_records(query: str) -> list[dict]:
    try:
        with sqlite3.connect(DB_PATH) as conn:
            rows = conn.execute(
                "SELECT phone, full_name, notes, updated_at FROM records"
            ).fetchall()
        return [
            {"phone": phone, "name": name, "note": note or "", "updated_at": updated_at or ""}
            for phone, name, note, updated_at in rows
            if _source_matches(query, phone, name, note)
        ]
    except Exception as exc:
        _log_source_error("records", exc)
        return []


def _source_phone_lookups(query: str) -> list[dict]:
    try:
        with sqlite3.connect(DB_PATH) as conn:
            rows = conn.execute(
                "SELECT e164, raw_input, country_name, carrier_name, line_type, timezones, is_valid, created_at "
                "FROM phone_lookups"
            ).fetchall()
        return [
            {
                "phone": e164 or raw_input,
                "country": country,
                "carrier": carrier,
                "line_type": line_type,
                "timezones": timezones,
                "valid": valid,
                "created_at": created_at,
            }
            for e164, raw_input, country, carrier, line_type, timezones, valid, created_at in rows
            if _source_matches(query, e164, raw_input, country, carrier)
        ]
    except Exception as exc:
        _log_source_error("phone_lookups", exc)
        return []


def _source_web_pages(query: str, chat_id: int | None = None) -> list[dict]:
    try:
        with sqlite3.connect(DB_PATH) as conn:
            if chat_id is None:
                rows = conn.execute(
                    "SELECT id, url, title, content, created_at FROM web_pages ORDER BY id DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, url, title, content, created_at FROM web_pages "
                    "WHERE chat_id = ? ORDER BY id DESC",
                    (chat_id,),
                ).fetchall()
        matches = []
        query_folded = query.casefold()
        for page_id, url, title, content, created_at in rows:
            if not _source_matches(query, url, title, content):
                continue
            content = content or ""
            position = content.casefold().find(query_folded)
            position = max(position, 0)
            start = max(position - 100, 0)
            end = min(position + max(len(query), 1) + 140, len(content))
            snippet = ("…" if start else "") + content[start:end] + ("…" if end < len(content) else "")
            matches.append({
                "id": page_id,
                "url": url,
                "title": title or url,
                "snippet": snippet,
                "created_at": created_at,
            })
        return matches
    except Exception as exc:
        _log_source_error("web_pages", exc)
        return []


def _gather_local_sources(query: str, chat_id: int | None = None) -> dict:
    return {
        "names": _source_phone_names(query),
        "accounts": _source_phone_accounts(query),
        "records": _source_records(query),
        "lookups": _source_phone_lookups(query),
        "web_pages": _source_web_pages(query, chat_id),
    }


def _source_numverify(e164: str, region: str) -> dict:
    access_key = os.getenv("NUMVERIFY_KEY", "").strip()
    if not access_key:
        return {}
    try:
        response = requests.get(
            "https://apilayer.net/api/validate",
            params={
                "access_key": access_key,
                "number": e164.lstrip("+"),
                "country_code": region,
                "format": 1,
            },
            timeout=8,
        )
        response.raise_for_status()
        data = response.json()
        if not data.get("success", True):
            raise ValueError("Numverify reported an unsuccessful response.")
        return {
            "source": "Numverify",
            "valid": data.get("valid"),
            "country": data.get("country_name"),
            "region": data.get("location"),
            "carrier": data.get("carrier"),
            "line_type": data.get("line_type"),
        }
    except Exception as exc:
        _log_source_error("Numverify", exc)
        return {}


async def send_menu_phone_card(chat_id: int, raw_number: str, region: str) -> None:
    try:
        parsed = phonenumbers.parse(raw_number.strip(), region)
        if not phonenumbers.is_valid_number(parsed):
            await send_msg(
                chat_id,
                "الرقم غير صالح وفق بيانات phonenumbers. تحقق من الدولة ورقم الهاتف.",
                reply_markup=_menu_back_keyboard(),
            )
            return
        e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        info = analyze_phone_full(e164, save_lookup=True)
    except Exception:
        await send_msg(
            chat_id,
            "تعذر تحليل الرقم. أرسل رقمًا صالحًا يتبع الدولة التي اخترتها.",
            reply_markup=_menu_back_keyboard(),
        )
        return

    message = _format_menu_phone_card(e164, info, region, chat_id)
    await send_msg(chat_id, message[:3900], reply_markup=_menu_back_keyboard())


def _format_menu_phone_card(e164: str, info: dict, region: str, chat_id: int | None = None) -> str:
    data = _gather_local_sources(e164, chat_id)
    lines = [
        f"📞 <b>بطاقة الرقم:</b> <code>{html.escape(e164)}</code>",
        f"• الدولة: {html.escape(str(info.get('country') or 'غير محدد'))} — المصدر: phonenumbers",
        "• المنطقة: غير متاحة من بيانات الرقم — المصدر: phonenumbers",
        f"• المشغل: {html.escape(str(info.get('operator') or 'غير محدد'))} — المصدر: phonenumbers",
        f"• النوع: {html.escape(str(info.get('line_type') or 'غير محدد'))} — المصدر: phonenumbers",
        f"• الصلاحية: {'صالح' if info.get('valid') else 'غير صالح/غير مؤكد'} — المصدر: phonenumbers",
    ]

    optional = _source_numverify(e164, region)
    for key, label in (("country", "الدولة"), ("region", "المنطقة"), ("carrier", "المشغل"), ("line_type", "نوع الخط"), ("valid", "الصلاحية")):
        if optional.get(key) not in (None, ""):
            value = "صالح" if key == "valid" and optional[key] else "غير صالح" if key == "valid" else str(optional[key])
            lines.append(f"• {label}: {html.escape(value)} — المصدر: Numverify (اختياري)")

    lines.append("\n<b>الأسماء:</b>")
    if data["names"]:
        lines.extend(
            f"• {html.escape(item['name'] or '—')} — المصدر: phone_names"
            + (f" ({html.escape(item['label'])})" if item.get("label") else "")
            for item in data["names"][:15]
        )
    else:
        lines.append("• لا توجد أسماء محفوظة — المصدر: phone_names")

    lines.append("\n<b>الحسابات:</b>")
    if data["accounts"]:
        lines.extend(
            f"• {html.escape(item['platform'])}: {html.escape(item['account'])}"
            + (f" — {html.escape(item['note'])}" if item.get("note") else "")
            + " — المصدر: phone_accounts"
            for item in data["accounts"][:15]
        )
    else:
        lines.append("• لا توجد حسابات محفوظة — المصدر: phone_accounts")

    notes = [item["note"] for item in data["records"] if item.get("note")]
    lines.append("\n<b>الملاحظات:</b>")
    lines.extend(f"• {html.escape(note)} — المصدر: records.notes" for note in notes[:10])
    if not notes:
        lines.append("• لا توجد ملاحظات محفوظة — المصدر: records.notes")

    lines.append("\n<b>بيانات الفحص السابقة:</b>")
    if data["lookups"]:
        lines.extend(
            f"• {html.escape(str(item['country'] or item['carrier'] or 'بيانات أساسية محفوظة'))} "
            f"({html.escape(item['phone'] or e164)}) — المصدر: phone_lookups"
            for item in data["lookups"][:10]
        )
    else:
        lines.append("• لا توجد فحوصات سابقة — المصدر: phone_lookups")

    lines.append("\n<b>الصفحات المسحوبة التي تطابق الرقم:</b>")
    if data["web_pages"]:
        lines.extend(
            f"• <a href='{html.escape(item['url'], quote=True)}'>{html.escape(item['title'])}</a>"
            f" — المصدر: web_pages"
            for item in data["web_pages"][:10]
        )
    else:
        lines.append("• لا توجد صفحات مطابقة — المصدر: web_pages")
    lines.append(f"\n<b>آخر تحديث:</b> {html.escape(now_utc())} — المصدر: وقت إنشاء البطاقة")
    return "\n".join(lines)


async def send_menu_name_matches(chat_id: int, query: str) -> None:
    data = _gather_local_sources(query, chat_id)
    entries = []
    for item in data["names"]:
        entries.append((item.get("name") or item.get("phone") or "اسم محفوظ", item, "phone_names"))
    for item in data["accounts"]:
        entries.append((item.get("account") or item.get("platform") or "حساب محفوظ", item, "phone_accounts"))
    for item in data["web_pages"]:
        entries.append((item.get("title") or item.get("url") or "صفحة محفوظة", item, "web_pages"))
    if not entries:
        await send_msg(chat_id, "لا توجد مطابقات محلية. البحث لا يثبت هوية شخص.", reply_markup=_menu_back_keyboard())
        return

    cards = {}
    rows = []
    for index, (label, item, source) in enumerate(entries[:20]):
        phone = item.get("phone") or ""
        if phone and not phone.startswith("NO_PHONE:"):
            try:
                parsed = phonenumbers.parse(phone, None)
                info = analyze_phone_full(phone, save_lookup=False)
                card_text = _format_menu_phone_card(
                    phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
                    info,
                    phonenumbers.region_code_for_number(parsed),
                    chat_id,
                )
                card_text += f"\n\n<b>مصدر المطابقة:</b> {source}; التطابق لا يثبت هوية الشخص."
            except Exception:
                card_text = (
                    f"🔎 <b>{html.escape(label)}</b>\n"
                    f"• القيمة: {html.escape(str(item))} — المصدر: {source}\n"
                    "• المطابقة نصية ولا تثبت هوية شخص."
                )
        elif source == "web_pages":
            card_text = (
                f"🌐 <b>{html.escape(item.get('title') or 'صفحة محفوظة')}</b>\n"
                f"• الرابط: <a href='{html.escape(item.get('url') or '', quote=True)}'>{html.escape(item.get('url') or '')}</a>"
                f" — المصدر: web_pages\n"
                f"• النص: {html.escape(item.get('snippet') or '')} — المصدر: web_pages\n"
                "• المطابقة نصية ولا تثبت هوية شخص."
            )
        else:
            card_text = (
                f"🔎 <b>{html.escape(label)}</b>\n"
                f"• القيمة: {html.escape(str(item))} — المصدر: {source}\n"
                "• المطابقة نصية ولا تثبت هوية شخص."
            )
        cards[str(index)] = card_text[:3900]
        rows.append([{"text": label[:55], "callback_data": f"menu_card:{index}"}])
    MENU_CARDS[chat_id] = cards
    MENU_CARD_BACK[chat_id] = "menu_people"
    rows.append([{"text": "⬅️ رجوع للأرقام والأسماء", "callback_data": "menu_people"}])
    await send_msg(
        chat_id,
        f"مطابقات محلية لـ <b>{html.escape(query)}</b> (لا تثبت الهوية):\n"
        + "\n".join(f"• {html.escape(label)} — المصدر: {source}" for label, _, source in entries[:20]),
        reply_markup={"inline_keyboard": rows},
    )


async def send_menu_accounts(chat_id: int, raw_number: str, region: str = "") -> None:
    try:
        parsed = phonenumbers.parse(raw_number.strip(), region or None)
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("invalid phone")
        e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except Exception:
        await send_msg(chat_id, "أرسل رقمًا صالحًا للبحث عن الحسابات المحفوظة.", reply_markup=_menu_back_keyboard())
        return
    accounts = get_accounts_for_phone(e164)
    lines = [f"📒 <b>الحسابات المرتبطة بـ</b> <code>{html.escape(e164)}</code>"]
    lines.extend(
        f"• {html.escape(item['platform'])}: {html.escape(item['account'])}"
        + (f" — {html.escape(item['note'])}" if item.get("note") else "")
        + " — المصدر: phone_accounts"
        for item in accounts
    )
    if not accounts:
        lines.append("• لا توجد حسابات محفوظة — المصدر: phone_accounts")
    await send_msg(chat_id, "\n".join(lines), reply_markup=_menu_back_keyboard())


async def _handle_people_menu_callback(cq: dict, data: str) -> bool:
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    if not chat_id:
        return False
    if data == "menu_people":
        markup = {"inline_keyboard": [
            [{"text": "📞 بحث بالرقم", "callback_data": "menu_number_page:0"}],
            [{"text": "👤 بحث بالاسم", "callback_data": "menu_search_name"}],
            [{"text": "📒 الحسابات", "callback_data": "menu_accounts"}],
            [{"text": "⬅️ رجوع للقائمة", "callback_data": "btn_refresh"}],
        ]}
        await send_msg(chat_id, "📞 <b>الأرقام والأسماء</b>\nاختر نوع البحث:", reply_markup=markup)
    elif data.startswith(("menu_number_page:", "menu_regions:")):
        page = int(data.rsplit(":", 1)[1])
        await send_msg(chat_id, "اختر الدولة أو المنطقة لرقم الهاتف:", reply_markup=_phone_regions_keyboard(page))
    elif data.startswith("menu_region:"):
        _, region, page = data.split(":", 2)
        country_code = phonenumbers.country_code_for_region(region)
        if not country_code:
            await send_msg(chat_id, "تعذر تحديد مفتاح الدولة.", reply_markup=_menu_back_keyboard())
        else:
            PENDING_NET.pop(chat_id, None)
            PENDING_MENU_INPUT[chat_id] = {"mode": "phone", "region": region}
            await send_msg(
                chat_id,
                f"أرسل الرقم المحلي؛ سيتم استخدام مفتاح +{country_code}. "
                "مثال: اليمن 77xxxxxxx يصبح +96777xxxxxxx. أرسل /cancel للإلغاء.",
                reply_markup=_menu_back_keyboard(),
            )
    elif data == "menu_search_name":
        PENDING_NET.pop(chat_id, None)
        PENDING_MENU_INPUT[chat_id] = {"mode": "name"}
        await send_msg(chat_id, "أرسل الاسم للبحث في السجلات المحلية. أرسل /cancel للإلغاء.", reply_markup=_menu_back_keyboard())
    elif data == "menu_accounts":
        PENDING_NET.pop(chat_id, None)
        PENDING_MENU_INPUT[chat_id] = {"mode": "accounts"}
        await send_msg(chat_id, "أرسل الرقم بصيغة دولية للبحث عن الحسابات المحفوظة.", reply_markup=_menu_back_keyboard())
    elif data.startswith("menu_card:"):
        card = MENU_CARDS.get(chat_id, {}).get(data.split(":", 1)[1])
        if not card:
            await send_msg(chat_id, "انتهت صلاحية هذه المطابقة. أعد البحث.", reply_markup=_menu_back_keyboard())
        else:
            await send_msg(chat_id, card, reply_markup=_menu_back_keyboard(MENU_CARD_BACK.get(chat_id, "menu_people")))
    else:
        return False
    answer_callback(cq.get("id", ""))
    return True


async def send_menu_all_results(chat_id: int, query: str) -> None:
    data = _gather_local_sources(query, chat_id)
    entries = [
        (source, item)
        for source in ("names", "accounts", "records", "lookups", "web_pages")
        for item in data[source]
    ]
    if not entries:
        await send_msg(
            chat_id,
            f"لا توجد مطابقات محلية لـ <b>{html.escape(query)}</b>.",
            reply_markup=_menu_back_keyboard("menu_search"),
        )
        return

    cards = {}
    rows = []
    summaries = []
    for index, (source, item) in enumerate(entries[:20]):
        if source == "web_pages":
            label = item.get("title") or item.get("url") or "صفحة محفوظة"
            detail = (
                f"🌐 <b>{html.escape(label)}</b>\n"
                f"• الرابط: <a href='{html.escape(item.get('url') or '', quote=True)}'>{html.escape(item.get('url') or '')}</a>"
                " — المصدر: web_pages\n"
                f"• المقطع: {html.escape(item.get('snippet') or '')} — المصدر: web_pages\n"
                f"• آخر تحديث: {html.escape(item.get('created_at') or 'غير متاح')} — المصدر: web_pages"
            )
        elif source == "names":
            label = item.get("name") or item.get("phone") or "اسم محفوظ"
            detail = (
                f"👤 <b>{html.escape(label)}</b>\n"
                f"• الاسم: {html.escape(item.get('name') or '—')} — المصدر: phone_names\n"
                f"• الرقم: {html.escape(item.get('phone') or '—')} — المصدر: phone_names\n"
                f"• وسم المصدر: {html.escape(item.get('label') or 'غير محدد')} — المصدر: phone_names"
            )
        elif source == "accounts":
            label = item.get("account") or item.get("platform") or "حساب محفوظ"
            detail = (
                f"🔗 <b>{html.escape(label)}</b>\n"
                f"• المنصة: {html.escape(item.get('platform') or '—')} — المصدر: phone_accounts\n"
                f"• الحساب: {html.escape(item.get('account') or '—')} — المصدر: phone_accounts\n"
                f"• الرقم: {html.escape(item.get('phone') or '—')} — المصدر: phone_accounts\n"
                f"• الملاحظة: {html.escape(item.get('note') or '—')} — المصدر: phone_accounts"
            )
        elif source == "records":
            label = item.get("name") or item.get("phone") or "سجل محلي"
            detail = (
                f"🗂 <b>{html.escape(label)}</b>\n"
                f"• الاسم: {html.escape(item.get('name') or '—')} — المصدر: records.full_name\n"
                f"• الرقم: {html.escape(item.get('phone') or '—')} — المصدر: records.phone\n"
                f"• الملاحظة: {html.escape(item.get('note') or '—')} — المصدر: records.notes\n"
                f"• آخر تحديث: {html.escape(item.get('updated_at') or 'غير متاح')} — المصدر: records.updated_at"
            )
        else:
            label = item.get("phone") or "فحص محفوظ"
            detail = (
                f"📊 <b>{html.escape(label)}</b>\n"
                f"• الدولة: {html.escape(item.get('country') or '—')} — المصدر: phone_lookups\n"
                f"• المشغل: {html.escape(item.get('carrier') or '—')} — المصدر: phone_lookups\n"
                f"• نوع الخط: {html.escape(item.get('line_type') or '—')} — المصدر: phone_lookups\n"
                f"• المناطق الزمنية: {html.escape(item.get('timezones') or '—')} — المصدر: phone_lookups\n"
                f"• الصلاحية المسجلة: {html.escape(str(item.get('valid')))} — المصدر: phone_lookups\n"
                f"• تاريخ الفحص: {html.escape(item.get('created_at') or '—')} — المصدر: phone_lookups"
            )
        cards[str(index)] = detail[:3900]
        rows.append([{"text": label[:55], "callback_data": f"menu_card:{index}"}])
        source_name = {
            "names": "phone_names",
            "accounts": "phone_accounts",
            "records": "records",
            "lookups": "phone_lookups",
            "web_pages": "web_pages",
        }[source]
        summaries.append(f"• {html.escape(label)} — المصدر: {source_name}")

    MENU_CARDS[chat_id] = cards
    MENU_CARD_BACK[chat_id] = "menu_search"
    rows.append([{"text": "⬅️ رجوع", "callback_data": "menu_search"}])
    await send_msg(
        chat_id,
        f"نتائج البحث المحلي عن <b>{html.escape(query)}</b>:\n" + "\n".join(summaries),
        reply_markup={"inline_keyboard": rows},
    )


async def _handle_search_menu_callback(cq: dict, data: str) -> bool:
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    if not chat_id:
        return False
    if data == "menu_search":
        markup = {"inline_keyboard": [
            [{"text": "🔎 البحث الشامل (/all)", "callback_data": "menu_search_all"}],
            [{"text": "📚 الصفحات المسحوبة", "callback_data": "menu_saved_pages"}],
            [{"text": "📥 سحب صفحة", "callback_data": "menu_grab"}],
            [{"text": "⬅️ رجوع للقائمة", "callback_data": "btn_refresh"}],
        ]}
        await send_msg(chat_id, "🔎 <b>البحث وسحب الصفحات</b>", reply_markup=markup)
    elif data == "menu_search_all":
        PENDING_NET.pop(chat_id, None)
        PENDING_MENU_INPUT[chat_id] = {"mode": "search_all"}
        await send_msg(
            chat_id,
            "أرسل كلمة أو رقم للبحث في قواعدك المحلية. /cancel للإلغاء.",
            reply_markup=_menu_back_keyboard("menu_search"),
        )
    elif data == "menu_saved_pages":
        try:
            with sqlite3.connect(DB_PATH) as conn:
                pages = conn.execute(
                    "SELECT id, url, title, content, created_at FROM web_pages "
                    "WHERE chat_id = ? ORDER BY id DESC LIMIT 20",
                    (chat_id,),
                ).fetchall()
        except Exception as exc:
            _log_source_error("web_pages", exc)
            pages = []
        if not pages:
            await send_msg(
                chat_id,
                "لا توجد صفحات محفوظة لهذه المحادثة — المصدر: web_pages.",
                reply_markup=_menu_back_keyboard("menu_search"),
            )
        else:
            cards = {}
            rows = []
            for index, (_, url, title, content, created_at) in enumerate(pages):
                label = title or url
                snippet = (content or "")[:260]
                cards[str(index)] = (
                    f"🌐 <b>{html.escape(label)}</b>\n"
                    f"• الرابط: <a href='{html.escape(url, quote=True)}'>{html.escape(url)}</a> — المصدر: web_pages\n"
                    f"• المحتوى: {html.escape(snippet)} — المصدر: web_pages\n"
                    f"• آخر تحديث: {html.escape(created_at or 'غير متاح')} — المصدر: web_pages"
                )
                rows.append([{"text": label[:55], "callback_data": f"menu_card:{index}"}])
            MENU_CARDS[chat_id] = cards
            MENU_CARD_BACK[chat_id] = "menu_search"
            rows.append([{"text": "⬅️ رجوع", "callback_data": "menu_search"}])
            await send_msg(
                chat_id,
                "📚 <b>الصفحات المسحوبة لهذه المحادثة</b> — المصدر: web_pages",
                reply_markup={"inline_keyboard": rows},
            )
    elif data == "menu_grab":
        PENDING_NET.pop(chat_id, None)
        PENDING_MENU_INPUT[chat_id] = {"mode": "grab_url"}
        await send_msg(
            chat_id,
            "أرسل رابط صفحة HTTP أو HTTPS عامة لسحبها. /cancel للإلغاء.",
            reply_markup=_menu_back_keyboard("menu_search"),
        )
    else:
        return False
    answer_callback(cq.get("id", ""))
    return True


async def _handle_network_menu_callback(cq: dict, data: str) -> bool:
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    if not chat_id:
        return False
    if data == "menu_network":
        rows = [
            [{"text": "🛰 IP", "callback_data": "net_ip"}, {"text": "🔌 MAC", "callback_data": "net_mac"}],
            [{"text": "🌍 النطاق", "callback_data": "net_domain"}, {"text": "🔎 بحث شامل للشبكة", "callback_data": "net_all"}],
            [{"text": "🔎 DNS", "callback_data": "menu_dns"}, {"text": "📄 WHOIS", "callback_data": "menu_whois"}],
        ]
        if _is_owner_account((cq.get("from") or {}).get("id")):
            rows.append([{"text": "🛡️ أدوات الحماية (مالك البوت)", "callback_data": "net_menu_sec"}])
        rows.append([{"text": "⬅️ رجوع للقائمة", "callback_data": "btn_refresh"}])
        await send_msg(
            chat_id,
            "🌐 <b>تحليل الشبكة</b>\nالمصادر: bot_lookups وDNS/WHOIS المتاحان في المشروع.",
            reply_markup={"inline_keyboard": rows},
        )
    elif data in ("menu_dns", "menu_whois"):
        mode = "dns" if data == "menu_dns" else "whois"
        PENDING_NET.pop(chat_id, None)
        PENDING_MENU_INPUT[chat_id] = {"mode": mode}
        await send_msg(
            chat_id,
            "أرسل نطاقًا عامًا للاستعلام. النتائج من DNS/WHOIS؛ أرسل /cancel للإلغاء.",
            reply_markup=_menu_back_keyboard("menu_network"),
        )
    else:
        return False
    answer_callback(cq.get("id", ""))
    return True


async def _handle_osent_menu_callback(cq: dict, data: str) -> bool:
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    if not chat_id:
        return False
    if data == "menu_osent":
        rows = [
            [{"text": "IP", "callback_data": "menu_osent_type:ip"}, {"text": "IPv6", "callback_data": "menu_osent_type:ipv6"}],
            [{"text": "موقع", "callback_data": "menu_osent_type:website"}, {"text": "بريد إلكتروني", "callback_data": "menu_osent_type:email"}],
            [{"text": "MAC", "callback_data": "menu_osent_type:mac"}, {"text": "هاتف", "callback_data": "menu_osent_type:phone"}],
            [{"text": "📖 ReconDog (معلومات الأدوات)", "callback_data": "menu_dog_info"}],
            [{"text": "⬅️ رجوع للقائمة", "callback_data": "btn_refresh"}],
        ]
        await send_msg(
            chat_id,
            "🔎 <b>OSENT وReconDog</b>\n"
            "OSENT يستعلم من محرك المشروع المحلي. شاشة ReconDog تعرض تعريفات الخيارات فقط.",
            reply_markup={"inline_keyboard": rows},
        )
    elif data.startswith("menu_osent_type:"):
        query_type = data.split(":", 1)[1]
        if query_type not in ("ip", "ipv6", "website", "email", "mac", "phone"):
            await send_msg(chat_id, "نوع OSENT غير معروف.", reply_markup=_menu_back_keyboard("menu_osent"))
        else:
            PENDING_NET.pop(chat_id, None)
            PENDING_MENU_INPUT[chat_id] = {"mode": "osent", "query_type": query_type}
            await send_msg(
                chat_id,
                f"أرسل قيمة {html.escape(query_type)} للاستعلام عبر OSENT المحلي. /cancel للإلغاء.",
                reply_markup=_menu_back_keyboard("menu_osent"),
            )
    elif data == "menu_dog_info":
        await send_msg(
            chat_id,
            "🐶 <b>خيارات ReconDog — معلومات فقط</b>\n"
            "اختر خيارًا لعرض وصفه. هذه الشاشة لا تبدأ أي فحص.",
            reply_markup=_build_dog_info_keyboard(),
        )
    elif data.startswith("dog_info:"):
        option = data.split(":", 1)[1].strip()
        info = DOG_OPTION_DETAILS.get(option)
        if not info:
            await send_msg(
                chat_id,
                "خيار ReconDog غير معروف.",
                reply_markup=_menu_back_keyboard("menu_osent"),
            )
        else:
            name, description, when_use, output_description, _ = info
            details = (
                f"📌 <b>{html.escape(name)}</b>\n"
                "━━━━━━━━━━━━━━\n"
                f"• <b>الوظيفة:</b> {html.escape(description)}\n"
                f"• <b>متى يُستخدم:</b> {html.escape(when_use)}\n"
                f"• <b>ماذا يخرج:</b> {html.escape(output_description)}\n"
                "• معلومات تعريفية فقط؛ لا يتم تشغيل فحص من هذه القائمة.\n"
                "المصدر: وصف خيارات ReconDog في المشروع."
            )
            await send_msg(
                chat_id,
                details,
                reply_markup=_menu_back_keyboard("menu_osent"),
            )
    else:
        return False
    answer_callback(cq.get("id", ""))
    return True


async def _handle_stats_menu_callback(cq: dict, data: str) -> bool:
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    if not chat_id:
        return False
    if data == "menu_stats":
        rows = [
            [{"text": "📊 عرض الإحصائيات", "callback_data": "menu_stats_view"}],
        ]
        if OWNER_CHAT_ID and OWNER_CHAT_ID.isdecimal():
            rows.append([
                {"text": "📤 تصدير JSON", "callback_data": "menu_export_json"},
                {"text": "📤 تصدير CSV", "callback_data": "menu_export_csv"},
            ])
        rows.append([{"text": "⬅️ رجوع للقائمة", "callback_data": "btn_refresh"}])
        await send_msg(
            chat_id,
            "📊 <b>الإحصائيات والتصدير</b>\n"
            "التصدير يحتوي البيانات المحلية؛ أزراره متاحة لمالك البوت فقط عند ضبط OWNER_CHAT_ID.",
            reply_markup={"inline_keyboard": rows},
        )
    elif data == "menu_stats_view":
        await send_msg(
            chat_id,
            build_stats_report(),
            reply_markup=_menu_back_keyboard("menu_stats"),
        )
    elif data in ("menu_export_json", "menu_export_csv"):
        if not _is_owner_account((cq.get("from") or {}).get("id")):
            await send_msg(chat_id, "تصدير قاعدة البيانات متاح لمالك البوت فقط.")
            answer_callback(cq.get("id", ""))
            return True
        fmt = "json" if data.endswith("json") else "csv"
        info_msg = export_database_file(fmt)
        match = re.search(r"<code>([^<]+)</code>", info_msg)
        out_file = match.group(1) if match else ""
        if not out_file or not Path(out_file).is_file():
            await send_msg(chat_id, info_msg, reply_markup=_menu_back_keyboard("menu_stats"))
        else:
            sent = await send_doc(
                chat_id,
                out_file,
                caption=(info_msg + "\nالمصدر: export_database_file؛ أسماء الجداول والأعمدة في الملف تحدد مصدر كل سجل.")[:1024],
            )
            await send_msg(
                chat_id,
                "تم إرسال التصدير." if sent else "تعذر إرسال ملف التصدير.",
                reply_markup=_menu_back_keyboard("menu_stats"),
            )
    else:
        return False
    answer_callback(cq.get("id", ""))
    return True


def _build_dog_info_keyboard() -> dict:
    keys = sorted(DOG_OPTION_DETAILS, key=int)
    rows = []
    for index in range(0, len(keys), 2):
        rows.append([
            {"text": DOG_OPTION_DETAILS[key][0], "callback_data": f"dog_info:{key}"}
            for key in keys[index:index + 2]
        ])
    rows.append([{"text": "⬅️ رجوع", "callback_data": "menu_osent"}])
    return {"inline_keyboard": rows}


async def direct_grab_to_bot(chat_id: int, target_url: str, out_dir: str | None = None):
    """سحب ملفات الصفحة وإرسالها مباشرة إلى محادثة البوت داخل مجلد خاص بالمحادثة."""
    if not out_dir:
        out_dir = build_chat_grab_dir(chat_id)
    clean_url = target_url.strip()

    await send_msg(
        chat_id,
        f"⏳ <b>جارٍ سحب ملفات الصفحة:</b>\n<code>{html.escape(clean_url)}</code>",
    )
    try:
        saved_files = await asyncio.to_thread(grab_webpage_files, clean_url, out_dir)
    except Exception as exc:
        await send_msg(
            chat_id,
            f"❌ <b>تعذر سحب الصفحة:</b>\n<code>{html.escape(str(exc))}</code>",
            reply_markup=build_main_menu_keyboard(),
        )
        return

    index_path = os.path.join(out_dir, "index.html")
    try:
        await asyncio.to_thread(_save_web_page, chat_id, clean_url, index_path)
    except Exception as exc:
        print("تعذر حفظ محتوى الصفحة المسحوبة في قاعدة البيانات:", exc)

    sent_count = 0
    for fpath in saved_files:
        if os.path.isfile(fpath) and os.path.getsize(fpath) > 0:
            try:
                await send_doc(chat_id, fpath, caption=os.path.basename(fpath))
                sent_count += 1
            except Exception:
                continue

    await send_msg(
        chat_id,
        f"✅ <b>اكتمل السحب المباشر:</b> تم إرسال <b>{sent_count}</b> ملف/ملفات إلى البوت.",
        reply_markup=build_main_menu_keyboard(),
    )


NET_TEXTS = {
    "net_ip": "🛰 فحص IP\n━━━━━━━━━━\nيعرض: الجهة المالكة للعنوان، نوع التخصيص، ونطاق العناوين (البداية والنهاية).\nالاستخدام:\n/ip 8.8.8.8",
    "net_mac": "🔌 شركة MAC\n━━━━━━━━━━\nيعرض: الشركة المصنّعة لبطاقة الشبكة من عنوان MAC.\nالاستخدام:\n/mac 44:38:39:ff:ef:57",
    "net_domain": "🌍 معلومات نطاق\n━━━━━━━━━━\nيعرض: حالة النطاق، تاريخ التسجيل، تاريخ الانتهاء، وخوادم الأسماء.\nالاستخدام:\n/domain github.com",
    "net_all": "🔎 شامل ببصمة نصر الرويشان\n━━━━━━━━━━\nيتعرف على نوع المُدخل تلقائياً:\n• IP: معلومات العنوان\n• MAC: الشركة المصنّعة\n• نطاق: معلوماته + عناوين IP التي يشير إليها + معلومات أول عنوان\nالاستخدام:\n/net github.com",
}

for _t in ("ip", "website", "email", "mac", "ipv6", "phone"):
    NET_TEXTS["net_os_" + _t] = "🔎 OSENT - " + _t + "\n━━━━━━━━━━\nبحث عبر محرك OSENT المحلي."

async def _net_callback(cq, data):
    import asyncio, requests
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    def _post(method, payload):
        return requests.post(f"{TELEGRAM_API}/{method}", json=payload, timeout=15)
    await asyncio.to_thread(_post, "answerCallbackQuery", {"callback_query_id": cq.get("id")})
    if not chat_id:
        return
    import bot_extras
    if data in OWNER_ONLY_NETWORK_TOOLS and not _is_owner_account((cq.get("from") or {}).get("id")):
        await asyncio.to_thread(
            _post,
            "sendMessage",
            {"chat_id": chat_id, "text": "هذه الأداة متاحة لمالك البوت فقط."},
        )
        return
    if data in bot_extras.MENUS:
        text, kb = bot_extras.MENUS[data]
    elif data == "btn_refresh":
        text = WELCOME_TXT
        kb = build_main_menu_keyboard()
    elif data == "btn_nasr":
        text = HUB_TXT
        rows = [
            row for row in HUB_KB["inline_keyboard"]
            if not any(button.get("callback_data") == "net_menu_sec" for button in row)
        ]
        if _is_owner_account((cq.get("from") or {}).get("id")):
            rows.append([{"text": "🛡️ أدوات الحماية", "callback_data": "net_menu_sec"}])
        kb = {"inline_keyboard": rows}
    elif data == "btn_net":
        text = ("🌐 أدوات الشبكة\n━━━━━━━━━━\n"
                "🛰 فحص IP: الجهة المالكة ونطاق العناوين\n"
                "🔌 شركة MAC: الشركة المصنّعة للجهاز\n"
                "🌍 معلومات نطاق: التسجيل والانتهاء وخوادم الأسماء\n"
                "🔎 شامل ببصمة نصر الرويشان: يجمع الكل تلقائياً حسب نوع المُدخل")
        kb = {"inline_keyboard": [
            [{"text": "🛰 فحص IP", "callback_data": "net_ip"}, {"text": "🔌 شركة MAC", "callback_data": "net_mac"}],
            [{"text": "🌍 معلومات نطاق", "callback_data": "net_domain"}],
            [{"text": "🔎 شامل ببصمة نصر الرويشان", "callback_data": "net_all"}],
            [{"text": "🔎 OSENT IP", "callback_data": "net_os_ip"}, {"text": "🔎 OSENT موقع", "callback_data": "net_os_website"}],
            [{"text": "🔎 OSENT إيميل", "callback_data": "net_os_email"}, {"text": "🔎 OSENT MAC", "callback_data": "net_os_mac"}],
            [{"text": "🔎 OSENT IPv6", "callback_data": "net_os_ipv6"}],
            [{"text": "⬅️ رجوع للقائمة", "callback_data": "btn_refresh"}],
        ]}
    else:
        text = {**NET_TEXTS, **bot_extras.EXTRA_TEXTS}.get(data, "خيار غير معروف.")
        if data in NET_TEXTS or data in bot_extras.EXTRA_TEXTS:
            PENDING_MENU_INPUT.pop(chat_id, None)
            PENDING_NET[chat_id] = data
            text += "\n\n✍️ أرسل الآن القيمة في رسالة عادية."
        back_callback = "net_menu_sec" if data in OWNER_ONLY_NETWORK_TOOLS else "menu_network"
        kb = {"inline_keyboard": [[{"text": "⬅️ رجوع", "callback_data": back_callback}]]}
    await asyncio.to_thread(_post, "sendMessage", {"chat_id": chat_id, "text": text, "reply_markup": kb})


async def handle_callback_query_legacy(cq: dict):
    data = cq.get("data", "") or ""
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    if chat_id:
        PENDING_MENU_INPUT.pop(chat_id, None)
        PENDING_NET.pop(chat_id, None)
    if await _handle_people_menu_callback(cq, data):
        return
    if await _handle_search_menu_callback(cq, data):
        return
    if await _handle_network_menu_callback(cq, data):
        return
    if await _handle_osent_menu_callback(cq, data):
        return
    if await _handle_stats_menu_callback(cq, data):
        return
    if data in ("btn_net", "btn_nasr", "btn_refresh") or data.startswith("net_"):
        await _net_callback(cq, data)
        return
    await _legacy_orig(cq)


async def _legacy_orig(cq: dict):
    """معالجة الضغط على الأزرار في تيليجرام."""
    cq_id = cq.get("id")
    msg = cq.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    data = (cq.get("data") or "").strip()
    if not chat_id:
        return

    responses = {
        "btn_phone": "🔍 <b>بحث بالأرقام:</b>\nأرسل الأمر:\n<code>/phone +9677XXXXXXX</code>",
        "btn_name": "👤 <b>بحث بالاسم:</b>\nأرسل الأمر:\n<code>/name الاسم الكامل</code>",
        "btn_search": "🌐 <b>بحث شامل:</b>\nأرسل الأمر:\n<code>/search كلمة_أو_رقم</code>",
        "btn_grab": "📥 <b>سحب صفحة:</b>\nأرسل الأمر:\n<code>/grab https://github.com</code>\nأو:\n<code>/pull https://github.com</code>",
        "btn_copy": "📋 <b>نسخ الأوامر الجاهزة:</b>\n<code>/phone +9677XXXXXXX</code>\n<code>/name الاسم</code>\n<code>/search كلمة</code>\n<code>/grab https://github.com</code>",
        "btn_add": "🏷️ <b>إضافة اسم أو لقب:</b>\n<code>/add الاسم | +9677XXXXXXX | ملاحظة</code>\n<code>/alias +9677XXXXXXX | اسم إضافي</code>",
        "btn_refresh": "🧭 <b>القائمة الرئيسية</b>\nاختر الزر المطلوب أو أرسل الأمر مباشرة:",
    }

    if data in responses:
        await send_msg(chat_id, responses[data], reply_markup=build_main_menu_keyboard())
    elif data == "btn_dog":
        await send_msg(
            chat_id,
            "🐶 <b>خيارات ReconDog — معلومات فقط</b>\n"
            "اختر خيارًا لعرض وصفه. هذه الشاشة لا تبدأ أي فحص.",
            reply_markup=_build_dog_info_keyboard(),
        )

    if cq_id:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                await client.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/answerCallbackQuery",
                    json={"callback_query_id": cq_id},
                )
        except Exception:
            pass


import inspect


async def bot_loop():
    offset = 0
    async with httpx.AsyncClient(timeout=35.0) as client:
        await client.post(f"{TELEGRAM_API}/deleteWebhook")
        print("البوت يعمل الآن... أرسل /start في تيليجرام.")
        while True:
            try:
                res = await client.get(f"{TELEGRAM_API}/getUpdates", params={"offset": offset, "timeout": 25})
                data = res.json()
                if data.get("ok"):
                    for item in data.get("result", []):
                        offset = item["update_id"] + 1
                        try:
                            if "callback_query" in item:
                                cq = item["callback_query"]
                                await handle_callback_query_legacy(cq)
                            if "message" in item:
                                await handle_message(item["message"])
                        except Exception as exc:
                            print("خطأ في معالجة التحديث:", exc)
                            traceback.print_exc()
            except Exception as e:
                print("خطأ مؤقت في الاتصال:", e)
                await asyncio.sleep(3)


def main():
    init_db()
    t = threading.Thread(target=start_web_server, daemon=True)
    t.start()
    print("واجهة الويب تعمل على: http://127.0.0.1:8000")
    asyncio.run(bot_loop())



# === TELEGRAM_DNS_WHOIS_COMMANDS ===
import urllib.request as _tg_urllib_req
import urllib.parse as _tg_urllib_parse

def _format_dns_whois_for_telegram(raw_domain: str, mode: str = "both") -> str:
    res = perform_dns_whois_lookup(raw_domain)
    dom = res.get("domain", raw_domain)
    lines = [f"📌 النطاق: {dom}"]
    if mode in ("both", "dns"):
        dns_data = res.get("dns") or {}
        lines.append("\n🌐 سجلات DNS:")
        for rtype in ("A", "AAAA", "NS", "MX", "TXT"):
            vals = dns_data.get(rtype) or []
            joined = ", ".join(str(x) for x in vals) if vals else "لا توجد سجلات"
            lines.append(f"• {rtype}: {joined} — المصدر: DNS")
        if dns_data.get("error"):
            lines.append(f"• ملاحظة DNS: {dns_data['error']} — المصدر: DNS")
    if mode in ("both", "whois"):
        w_text = (res.get("whois") or "").strip()
        if len(w_text) > 2500:
            w_text = w_text[:2500] + "\n... (تم اختصار المخرجات الطويلة)"
        lines.append("\n📄 بيانات WHOIS:")
        lines.append((w_text or "لا توجد بيانات متاحة") + " — المصدر: WHOIS")
    return "\n".join(lines)

def _tg_send_text(token: str, chat_id, text: str) -> None:
    if not token or chat_id is None:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    chunk_size = 3800
    msg = str(text or "")
    for i in range(0, len(msg), chunk_size):
        part = msg[i:i + chunk_size]
        data = _tg_urllib_parse.urlencode({
            "chat_id": str(chat_id),
            "text": part,
            "disable_web_page_preview": "true",
        }).encode("utf-8")
        try:
            req = _tg_urllib_req.Request(url, data=data, method="POST")
            with _tg_urllib_req.urlopen(req, timeout=15):
                pass
        except Exception as _err:
            print(f"[TG_SEND_ERR] {_err}")

def handle_dns_whois_tg_command(text: str, chat_id, token: str = "") -> bool:
    cmd_text = (text or "").strip()
    if not cmd_text:
        return False
    parts = cmd_text.split(maxsplit=1)
    raw_cmd = parts[0].split("@")[0].lower()
    if raw_cmd not in ("/dns", "/whois", "/lookup"):
        return False
    arg = parts[1].strip() if len(parts) > 1 else ""
    active_token = (
        token
        or globals().get("BOT_TOKEN")
        or globals().get("TELEGRAM_TOKEN")
        or globals().get("TOKEN")
        or ""
    )
    if not arg:
        _tg_send_text(
            active_token,
            chat_id,
            f"الاستخدام: {raw_cmd} <نطاق_مصرّح_به>\nمثال: {raw_cmd} github.com",
        )
        return True
    mode = "dns" if raw_cmd == "/dns" else ("whois" if raw_cmd == "/whois" else "both")
    try:
        reply = _format_dns_whois_for_telegram(arg, mode=mode)
    except Exception as _exc:
        reply = f"⚠️ تعذر تنفيذ الفحص: {_exc}"
    _tg_send_text(active_token, chat_id, reply)
    return True


if __name__ == "__main__":
    main()
