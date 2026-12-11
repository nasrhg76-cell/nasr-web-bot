import re, sys, json, os, sqlite3, subprocess, py_compile, urllib.request
from pathlib import Path

R = []
def ok(m): R.append(("✅", m))
def bad(m): R.append(("❌", m))
def warn(m): R.append(("⚠️", m))

root = Path(".")
main = Path("run_bot_and_web.py")
src = main.read_text(encoding="utf-8", errors="replace")

# 1) تجميع كل ملفات بايثون
for p in sorted(root.rglob("*.py")):
    if "backups" in p.parts or p.name == "selfcheck.py":
        continue
    try:
        py_compile.compile(str(p), doraise=True)
        ok(f"compile {p}")
    except Exception as e:
        bad(f"compile {p}: {e}")

# 2) أسماء غير معرفة
try:
    out = subprocess.run([sys.executable, "-m", "pyflakes", str(main)], capture_output=True, text=True).stdout
    und = [l for l in out.splitlines() if "undefined name" in l]
    (bad if und else ok)(f"undefined names: {len(und)}")
    for l in und[:15]: bad("   " + l)
except Exception as e:
    warn(f"pyflakes غير متاح: {e}")

# 3) الأوامر المعالجة
cmds = sorted(set(re.findall(r'["\'](/[a-z_]{2,20})["\']', src)))
ok(f"الأوامر الموجودة في الكود: {' '.join(cmds)}")

# 4) أزرار callback_data مقابل المعالج
cbs = set(re.findall(r'callback_data["\']?\s*[:=]\s*f?["\']([^"\'{}]+)', src))
m = re.search(r"def handle_callback_query.*?(?=\n(?:async )?def |\Z)", src, re.S)
body = m.group(0) if m else ""
if not body:
    bad("handle_callback_query غير موجودة")
else:
    miss = [c for c in sorted(cbs) if c not in body and c.split(":")[0] not in body]
    ok(f"أزرار callback: {len(cbs)}")
    (bad if miss else ok)(f"أزرار بلا معالج: {miss if miss else 'لا يوجد'}")

# 5) حلقة البوت
for name in ("async def bot_loop", "async def handle_message", "def handle_callback_query", "def init_db", "def start_web_server"):
    (ok if name in src else bad)(f"وجود {name}")

# 6) تيليجرام
tok = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")
if not tok:
    t = re.search(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b", src)
    tok = t.group(0) if t else None
    if not tok:
        for f in list(root.glob(".env")) + list(root.glob("*.json")) + list(root.glob("*.cfg")):
            t = re.search(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b", f.read_text(errors="ignore"))
            if t: tok = t.group(0); break
def tg(method):
    return json.load(urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/{method}", timeout=15))
if not tok:
    bad("لم أجد التوكن")
else:
    try:
        me = tg("getMe")["result"]; ok(f"getMe: @{me['username']}")
        wh = tg("getWebhookInfo")["result"]
        (bad if wh.get("url") else ok)(f"webhook: {wh.get('url') or 'غير مفعل (جيد)'}")
        if wh.get("last_error_message"): warn("آخر خطأ webhook: " + wh["last_error_message"])
    except Exception as e:
        bad(f"اتصال تيليجرام: {e}")

# 7) العملية وسجل الأخطاء
ps = subprocess.run(["pgrep", "-af", "run_bot_and_web.py"], capture_output=True, text=True).stdout.strip()
(ok if ps else bad)("العملية تعمل" if ps else "العملية متوقفة")
log = Path("bot_web.out")
if log.exists():
    errs = [l for l in log.read_text(errors="ignore").splitlines() if "Traceback" in l or "خطأ" in l or "Error" in l]
    (warn if errs else ok)(f"أخطاء في السجل: {len(errs)}")
    for l in errs[-5:]: warn("   " + l[:140])

# 8) قواعد البيانات
for db in list(root.rglob("*.db")) + list(root.rglob("*.sqlite*")):
    if "backups" in db.parts: continue
    try:
        c = sqlite3.connect(db)
        ts = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
        ok(f"db {db}: {len(ts)} جداول -> " + ", ".join(f"{t}({c.execute(f'select count(*) from {t}').fetchone()[0]})" for t in ts[:12]))
    except Exception as e:
        bad(f"db {db}: {e}")

# 9) واجهة الويب
for path in ("/", "/health", "/api/status"):
    try:
        r = urllib.request.urlopen("http://127.0.0.1:8000" + path, timeout=5)
        ok(f"web {path} -> {r.status}")
    except Exception as e:
        (warn if path != "/" else bad)(f"web {path}: {str(e)[:60]}")

print("\n".join(f"{a} {b}" for a, b in R))
print(f"\nالملخص: ✅{sum(a=='✅' for a,_ in R)}  ⚠️{sum(a=='⚠️' for a,_ in R)}  ❌{sum(a=='❌' for a,_ in R)}")
