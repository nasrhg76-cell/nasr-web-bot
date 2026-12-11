import os, re, ssl, time, socket, sqlite3, ipaddress, urllib.parse
from email import message_from_string
import requests, phonenumbers
from phonenumbers import carrier, geocoder, number_type, PhoneNumberType
from phonenumbers import timezone as pntz
import bot_lookups as bl

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extras.db")

def _db():
    c = sqlite3.connect(DB)
    c.execute("create table if not exists my_contacts(id integer primary key autoincrement, chat_id integer, name text, phone text, note text)")
    c.execute("create table if not exists spam_reports(number text, chat_id integer, category text, ts text, primary key(number, chat_id))")
    return c

def _num(q):
    q = q.strip()
    try:
        return phonenumbers.parse(q, None if q.startswith("+") else "YE")
    except Exception:
        return None

def _e164(q):
    n = _num(q)
    if n and phonenumbers.is_possible_number(n):
        return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164)
    return re.sub(r"\D", "", q)

def phone_tech(chat_id, q):
    n = _num(q)
    if not n or not phonenumbers.is_possible_number(n):
        return "صيغة الرقم غير صحيحة. اكتبه دولياً مثل +967771234567"
    T = {PhoneNumberType.MOBILE: "جوال", PhoneNumberType.FIXED_LINE: "ثابت",
         PhoneNumberType.FIXED_LINE_OR_MOBILE: "ثابت أو جوال", PhoneNumberType.VOIP: "VoIP",
         PhoneNumberType.TOLL_FREE: "مجاني", PhoneNumberType.PREMIUM_RATE: "مرتفع التكلفة"}
    f = phonenumbers.PhoneNumberFormat
    return "\n".join([
        "📞 تحليل تقني للرقم",
        "الصيغة الدولية: " + phonenumbers.format_number(n, f.INTERNATIONAL),
        "الصيغة المحلية: " + phonenumbers.format_number(n, f.NATIONAL),
        "الرمز الدولي: +" + str(n.country_code),
        "صالح: " + ("نعم" if phonenumbers.is_valid_number(n) else "لا"),
        "النوع: " + T.get(number_type(n), "غير معروف"),
        "الدولة/المنطقة: " + (geocoder.description_for_number(n, "ar") or phonenumbers.region_code_for_number(n) or "-"),
        "الشركة (حسب بادئة الرقم): " + (carrier.name_for_number(n, "en") or "غير متاح"),
        "المنطقة الزمنية: " + ", ".join(pntz.time_zones_for_number(n)),
        "ملاحظة: تحليل تقني للصيغة فقط، لا يكشف هوية صاحب الرقم."])

def contact_add(chat_id, t):
    p = [x.strip() for x in t.split("|")]
    if len(p) < 2 or not p[0] or not p[1]:
        return "الصيغة: الاسم | الرقم | ملاحظة (اختيارية)\nمثال: أحمد | +967771234567 | زميل"
    with _db() as c:
        c.execute("insert into my_contacts(chat_id,name,phone,note) values(?,?,?,?)",
                  (chat_id, p[0], _e164(p[1]), p[2] if len(p) > 2 else ""))
    return "✅ تم الحفظ في دليلك الخاص. لا يراه غيرك."

def contact_find(chat_id, t):
    t = t.strip()
    with _db() as c:
        if t == "*":
            rows = c.execute("select id,name,phone,note from my_contacts where chat_id=? order by id desc limit 30", (chat_id,)).fetchall()
        else:
            k = "%" + t + "%"
            rows = c.execute("select id,name,phone,note from my_contacts where chat_id=? and (name like ? or phone like ? or note like ?) limit 20", (chat_id, k, k, k)).fetchall()
    if not rows:
        return "لا نتائج في دليلك."
    return "📒 دليلك الخاص\n" + "\n".join("#%s %s — %s%s" % (i, n, p, (" (" + o + ")") if o else "") for i, n, p, o in rows)

def contact_del(chat_id, t):
    if not t.strip().isdigit():
        return "أرسل رقم السجل فقط، مثل: 3"
    with _db() as c:
        k = c.execute("delete from my_contacts where id=? and chat_id=?", (int(t), chat_id)).rowcount
    return "🗑 تم الحذف." if k else "لا يوجد سجل بهذا الرقم في دليلك."

CATS = ["احتيال", "إزعاج", "تسويق", "تهديد", "أخرى"]

def spam_report(chat_id, t):
    p = [x.strip() for x in t.split("|")]
    if len(p) < 2 or p[1] not in CATS:
        return "الصيغة: الرقم | النوع\nالأنواع: " + "، ".join(CATS) + "\nمثال: +967771234567 | احتيال"
    with _db() as c:
        c.execute("insert or replace into spam_reports values(?,?,?,?)", (_e164(p[0]), chat_id, p[1], time.strftime("%Y-%m-%d")))
    return "✅ سُجّل بلاغك. شكراً لمساهمتك."

def spam_check(chat_id, t):
    n = _e164(t)
    with _db() as c:
        rows = c.execute("select category,count(*) from spam_reports where number=? group by category", (n,)).fetchall()
    if not rows:
        return n + "\nلا توجد بلاغات مسجلة على هذا الرقم."
    return n + "\n🚫 عدد البلاغات: %d\n" % sum(r[1] for r in rows) + "\n".join("• %s: %d" % r for r in rows) + "\nملاحظة: بلاغات مستخدمين وليست حكماً قاطعاً."

def _host(q):
    q = q.strip()
    if "://" not in q:
        q = "//" + q
    return (urllib.parse.urlparse(q).hostname or "").lower()

def _public(host):
    if not host or "." not in host:
        return None, "اكتب نطاقاً صحيحاً"
    try:
        ips = {a[4][0] for a in socket.getaddrinfo(host, None)}
    except Exception:
        return None, "تعذر حلّ النطاق"
    for i in ips:
        a = ipaddress.ip_address(i)
        if a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast:
            return None, "مرفوض: العنوان داخلي أو غير عام"
    return sorted(ips), None

def _chain(url):
    hops = []
    for _ in range(6):
        ips, err = _public(_host(url))
        if err:
            return hops, None, err
        r = requests.get(url, timeout=10, allow_redirects=False, stream=True, headers={"User-Agent": "Mozilla/5.0"})
        hops.append((r.status_code, url))
        loc = r.headers.get("Location")
        r.close()
        if r.status_code in (301, 302, 303, 307, 308) and loc:
            url = urllib.parse.urljoin(url, loc)
            continue
        return hops, r, None
    return hops, None, "تحويلات كثيرة"

def ssl_check(chat_id, q):
    host = _host(q)
    ips, err = _public(host)
    if err:
        return err
    try:
        with socket.create_connection((host, 443), timeout=8) as s:
            with ssl.create_default_context().wrap_socket(s, server_hostname=host) as t:
                c = t.getpeercert(); ver = t.version(); ciph = t.cipher()[0]
    except ssl.SSLCertVerificationError as e:
        return "⚠️ فشل التحقق من الشهادة: " + str(e.verify_message)
    except Exception as e:
        return "تعذر الاتصال بالمنفذ 443: " + str(e)[:100]
    subj = dict(x[0] for x in c.get("subject", ())); iss = dict(x[0] for x in c.get("issuer", ()))
    days = int((ssl.cert_time_to_seconds(c["notAfter"]) - time.time()) / 86400)
    san = [v for k, v in c.get("subjectAltName", ()) if k == "DNS"][:8]
    state = "🟢 سارية" if days > 30 else ("🟠 تنتهي قريباً" if days > 0 else "🔴 منتهية")
    return "\n".join(["🔒 فحص شهادة SSL: " + host,
        "المُصدِر: " + iss.get("organizationName", "-"),
        "الموضوع: " + subj.get("commonName", "-"),
        "البداية: " + c["notBefore"], "النهاية: " + c["notAfter"],
        "الحالة: %s (%d يوم)" % (state, days),
        "إصدار TLS: " + str(ver), "التشفير: " + ciph,
        "أسماء بديلة: " + ", ".join(san)])

SEC = [("strict-transport-security", "HSTS"), ("content-security-policy", "CSP"),
       ("x-frame-options", "X-Frame-Options"), ("x-content-type-options", "X-Content-Type-Options"),
       ("referrer-policy", "Referrer-Policy"), ("permissions-policy", "Permissions-Policy")]

def hdr_check(chat_id, q):
    url = q.strip()
    if not url.startswith("http"):
        url = "https://" + url
    hops, r, err = _chain(url)
    if err:
        return err
    h = {k.lower(): v for k, v in r.headers.items()}
    ok = [n for k, n in SEC if k in h]; bad = [n for k, n in SEC if k not in h]
    lines = ["🧱 فحص رؤوس الأمان", "المسار: " + " ➜ ".join("%d %s" % x for x in hops),
             "الدرجة: %d/%d" % (len(ok), len(SEC)),
             "✅ موجود: " + (", ".join(ok) or "لا شيء"), "❌ ناقص: " + (", ".join(bad) or "لا شيء")]
    if "server" in h:
        lines.append("ℹ️ يكشف نوع الخادم: " + h["server"])
    if "x-powered-by" in h:
        lines.append("ℹ️ يكشف التقنية: " + h["x-powered-by"])
    return "\n".join(lines)

SHORT = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy", "ow.ly"}
BADTLD = {"zip", "mov", "xyz", "top", "click", "gq", "tk", "ml", "cf", "ga", "work", "country"}
WORDS = ("login", "verify", "secure", "account", "update", "bank", "password", "wallet", "free", "gift")

def url_check(chat_id, q):
    url = q.strip()
    if not url.startswith("http"):
        url = "http://" + url
    u = urllib.parse.urlparse(url); host = (u.hostname or "").lower()
    fl = []
    if u.scheme != "https": fl.append("لا يستخدم HTTPS")
    if "@" in u.netloc: fl.append("يحتوي @ لإخفاء الوجهة")
    try:
        ipaddress.ip_address(host); fl.append("عنوان IP بدل نطاق")
    except ValueError:
        pass
    if "xn--" in host: fl.append("نطاق Punycode (قد يقلّد حروفاً)")
    if host in SHORT: fl.append("رابط مختصر يخفي الوجهة")
    if host.rsplit(".", 1)[-1] in BADTLD: fl.append("امتداد نطاق شائع في الإساءة")
    if host.count(".") >= 4: fl.append("نطاقات فرعية كثيرة")
    if len(url) > 120: fl.append("رابط طويل جداً")
    w = [x for x in WORDS if x in host]
    if w: fl.append("كلمات حساسة في النطاق: " + ", ".join(w))
    hops, r, err = _chain(url)
    path = " ➜ ".join("%d %s" % x for x in hops) if hops else (err or "-")
    if len(hops) > 2: fl.append("تحويلات متعددة")
    return "\n".join(["🔗 فحص الرابط", "المسار: " + path, "عدد المؤشرات: %d" % len(fl)]
        + ["• " + x for x in fl] + ["ملاحظة: فحص مؤشرات وليس حكماً نهائياً بالأمان."])

def mail_check(chat_id, t):
    m = message_from_string(t)
    if not m.keys():
        return "الصق ترويسة البريد الكاملة (عرض الأصل / Show original) في رسالة واحدة."
    ar = " ".join(m.get_all("Authentication-Results") or [])
    def res(k):
        x = re.search(r"\b" + k + r"=(\w+)", ar, re.I)
        return x.group(1).lower() if x else "غير موجود"
    spf = res("spf")
    if spf == "غير موجود" and m.get("Received-SPF"):
        spf = m["Received-SPF"].split()[0].lower()
    dkim, dmarc = res("dkim"), res("dmarc")
    def dom(v):
        x = re.search(r"@([\w.-]+)", v or "")
        return x.group(1).lower() if x else ""
    frm, rp, rt = m.get("From", ""), m.get("Return-Path", ""), m.get("Reply-To", "")
    fl = []
    if spf != "pass": fl.append("SPF لم يمر (" + spf + ")")
    if dkim != "pass": fl.append("DKIM لم يمر (" + dkim + ")")
    if dmarc != "pass": fl.append("DMARC لم يمر (" + dmarc + ")")
    if dom(rp) and dom(frm) and dom(rp) != dom(frm): fl.append("نطاق Return-Path يختلف عن From")
    if rt and dom(rt) != dom(frm): fl.append("Reply-To يختلف عن From")
    recv = m.get_all("Received") or []
    ips = re.findall(r"\[(\d{1,3}(?:\.\d{1,3}){3})\]", recv[-1]) if recv else []
    return "\n".join(["✉️ تحليل ترويسة البريد", "From: " + frm[:80], "Return-Path: " + rp[:80],
        "SPF: %s | DKIM: %s | DMARC: %s" % (spf, dkim, dmarc),
        "أول جهة مرسِلة (IP): " + (ips[0] if ips else "غير ظاهر"),
        "عدد المؤشرات المشبوهة: %d" % len(fl)] + ["• " + x for x in fl])

TOOLS = {"net_ip": lambda c, t: bl.ip_info(t), "net_mac": lambda c, t: bl.mac_info(t),
         "net_domain": lambda c, t: bl.domain_info(t), "net_all": lambda c, t: bl.net_all(t),
         "net_phone": phone_tech, "net_c_add": contact_add, "net_c_find": contact_find,
         "net_c_del": contact_del, "net_s_report": spam_report, "net_s_check": spam_check,
         "net_ssl": ssl_check, "net_hdr": hdr_check, "net_url": url_check, "net_mail": mail_check}

def run_tool(kind, chat_id, text):
    try:
        out = TOOLS[kind](chat_id, text)
    except Exception as e:
        out = "حدث خطأ: " + str(e)[:120]
    return out[:3900]

EXTRA_TEXTS = {
 "net_phone": "📞 تحليل رقم\n━━━━━━━━━━\nيعرض: صحة الصيغة، الدولة، النوع (جوال/ثابت)، والمنطقة الزمنية. لا يكشف صاحب الرقم.\nمثال: +967771234567",
 "net_c_add": "📒 إضافة لدليلي\n━━━━━━━━━━\nدليل خاص بك وحدك.\nالصيغة: الاسم | الرقم | ملاحظة\nمثال: أحمد | +967771234567 | زميل",
 "net_c_find": "📒 بحث في دليلي\n━━━━━━━━━━\nيبحث في سجلاتك أنت فقط.\nأرسل اسماً أو جزءاً من رقم، أو * لعرض الكل.",
 "net_c_del": "🗑 حذف من دليلي\n━━━━━━━━━━\nأرسل رقم السجل الظاهر بجانب الاسم، مثل: 3",
 "net_s_report": "🚫 بلاغ عن رقم\n━━━━━━━━━━\nالصيغة: الرقم | النوع\nالأنواع: احتيال، إزعاج، تسويق، تهديد، أخرى\nمثال: +967771234567 | احتيال",
 "net_s_check": "🔍 سمعة رقم\n━━━━━━━━━━\nيعرض عدد بلاغات المستخدمين وأنواعها دون أي أسماء.\nمثال: +967771234567",
 "net_ssl": "🔒 فحص SSL\n━━━━━━━━━━\nيعرض: المُصدِر، تاريخ الانتهاء والأيام المتبقية، إصدار TLS.\nمثال: example.com",
 "net_hdr": "🧱 رؤوس الأمان\n━━━━━━━━━━\nيفحص HSTS وCSP وغيرها ويعرض الناقص.\nمثال: example.com",
 "net_url": "🔗 فحص رابط\n━━━━━━━━━━\nيكشف مؤشرات التصيّد ويتتبع التحويلات دون فتح الرابط في جهازك.\nأرسل الرابط كاملاً.",
 "net_mail": "✉️ تحليل بريد\n━━━━━━━━━━\nالصق ترويسة البريد الكاملة (عرض الأصل) لفحص SPF وDKIM وDMARC واختلاف المرسل.",
}

_BACK = [{"text": "⬅️ القائمة الرئيسية", "callback_data": "btn_refresh"}]
MENUS = {
 "net_menu_num": ("📞 أدوات الأرقام\n━━━━━━━━━━\n• تحليل تقني للرقم\n• دليلك الخاص (إضافة/بحث/حذف)\n• بلاغات الأرقام المزعجة وسمعتها", {"inline_keyboard": [
    [{"text": "📞 تحليل رقم", "callback_data": "net_phone"}],
    [{"text": "📒 إضافة لدليلي", "callback_data": "net_c_add"}, {"text": "📒 بحث في دليلي", "callback_data": "net_c_find"}],
    [{"text": "🗑 حذف من دليلي", "callback_data": "net_c_del"}],
    [{"text": "🚫 بلاغ عن رقم", "callback_data": "net_s_report"}, {"text": "🔍 سمعة رقم", "callback_data": "net_s_check"}],
    _BACK]}),
 "net_menu_sec": ("🛡️ أدوات الحماية\n━━━━━━━━━━\n• فحص شهادة SSL\n• رؤوس الأمان لموقع\n• كشف مؤشرات الروابط المشبوهة\n• تحليل ترويسة بريد التصيّد", {"inline_keyboard": [
    [{"text": "🔒 فحص SSL", "callback_data": "net_ssl"}, {"text": "🧱 رؤوس الأمان", "callback_data": "net_hdr"}],
    [{"text": "🔗 فحص رابط", "callback_data": "net_url"}, {"text": "✉️ تحليل بريد", "callback_data": "net_mail"}],
    _BACK]}),
}
