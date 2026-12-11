from datetime import datetime
from pathlib import Path
import csv
import html
import json
import re
import sqlite3


def _vcf_escape(val: str) -> str:
    s = str(val or "").replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "")
    return s.replace(";", "\\;").replace(",", "\\,").strip()


def _table_exists(cur, name: str) -> bool:
    row = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None


def _table_cols(cur, name: str) -> list[str]:
    return [r[1] for r in cur.execute(f"PRAGMA table_info({name})").fetchall()]


def _count_unique_phones(cur) -> int:
    phones = set()
    for t in ("records", "phone_names", "accounts", "phone_lookups"):
        if not _table_exists(cur, t):
            continue
        cols = _table_cols(cur, t)
        ph_cols = [c for c in ("phone", "phone_e164", "e164") if c in cols]
        for pc in ph_cols:
            rows = cur.execute(
                f"SELECT {pc} FROM {t} WHERE {pc} IS NOT NULL AND TRIM({pc}) != ''"
            ).fetchall()
            for r in rows:
                digits = "".join(ch for ch in str(r[0]) if ch.isdigit())
                if len(digits) >= 5:
                    phones.add(digits)
    return len(phones)


def _safe_count(cur, table_name: str) -> int:
    if not _table_exists(cur, table_name):
        return 0
    row = cur.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
    return int(row[0]) if row else 0


def build_stats_report(db_path) -> str:
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        phones_cnt = _count_unique_phones(cur)
        names_cnt = _safe_count(cur, "phone_names")
        accs_cnt = _safe_count(cur, "accounts")
        recs_cnt = _safe_count(cur, "records")
        lookups_cnt = _safe_count(cur, "phone_lookups")
        conn.close()
    except Exception as exc:
        return f"⚠️ تعذر قراءة الإحصائيات: <code>{html.escape(str(exc))}</code>"

    return (
        "📊 <b>إحصائيات مخازن قاعدة البيانات</b>\n"
        f"▫️ <b>الأرقام الفريدة:</b> <code>{phones_cnt}</code>\n"
        f"▫️ <b>الأسماء والتسميات:</b> <code>{names_cnt}</code>\n"
        f"▫️ <b>الحسابات المرتبطة:</b> <code>{accs_cnt}</code>\n"
        f"▫️ <b>السجلات والملاحظات:</b> <code>{recs_cnt}</code>\n"
        f"▫️ <b>عمليات الفحص المحفوظة:</b> <code>{lookups_cnt}</code>"
    )


def _collect_contacts(db_path, query_filter: str = "") -> list[dict]:
    qf = (query_filter or "").strip().lower()
    contacts_map: dict[str, dict] = {}

    def add_entry(ph_val, nm_val="", note_val="", acc_val=""):
        ph_clean = re.sub(r"[^+0-9]", "", str(ph_val or "").strip())
        digits = "".join(ch for ch in ph_clean if ch.isdigit())
        if len(digits) < 5:
            return
        if digits not in contacts_map:
            contacts_map[digits] = {
                "phone": ph_clean,
                "names": [],
                "accounts": [],
                "notes": [],
            }
        nm_clean = str(nm_val or "").strip()
        if nm_clean and nm_clean not in contacts_map[digits]["names"]:
            contacts_map[digits]["names"].append(nm_clean)
        ac_clean = str(acc_val or "").strip()
        if ac_clean and ac_clean not in contacts_map[digits]["accounts"]:
            contacts_map[digits]["accounts"].append(ac_clean)
        nt_clean = str(note_val or "").strip()
        if nt_clean and nt_clean not in contacts_map[digits]["notes"]:
            contacts_map[digits]["notes"].append(nt_clean)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    if _table_exists(cur, "phone_names"):
        cols = _table_cols(cur, "phone_names")
        ph_c = next((c for c in ("phone", "phone_e164", "e164") if c in cols), None)
        nm_c = next((c for c in ("name", "alias") if c in cols), None)
        nt_c = next((c for c in ("source", "note", "notes") if c in cols), None)
        if ph_c and nm_c:
            sel = f"{ph_c}, {nm_c}" + (f", {nt_c}" if nt_c else "")
            for r in cur.execute(f"SELECT {sel} FROM phone_names").fetchall():
                add_entry(r[0], r[1], r[2] if nt_c else "")

    if _table_exists(cur, "records"):
        cols = _table_cols(cur, "records")
        ph_c = next((c for c in ("phone", "phone_e164", "e164") if c in cols), None)
        nm_c = next((c for c in ("name", "full_name", "alias") if c in cols), None)
        nt_c = next((c for c in ("note", "notes", "details") if c in cols), None)
        if ph_c:
            nm_expr = nm_c if nm_c else "''"
            nt_expr = nt_c if nt_c else "''"
            for r in cur.execute(f"SELECT {ph_c}, {nm_expr}, {nt_expr} FROM records").fetchall():
                add_entry(r[0], r[1], r[2])

    if _table_exists(cur, "accounts"):
        cols = _table_cols(cur, "accounts")
        ph_c = next((c for c in ("phone", "phone_e164", "e164") if c in cols), None)
        pl_c = next((c for c in ("platform", "service", "network") if c in cols), None)
        ac_c = next((c for c in ("handle", "username", "account", "value", "url") if c in cols), None)
        if ph_c and ac_c:
            pl_expr = pl_c if pl_c else "'Account'"
            for r in cur.execute(f"SELECT {ph_c}, {pl_expr}, {ac_c} FROM accounts").fetchall():
                add_entry(r[0], "", "", f"{r[1]}: {r[2]}")

    conn.close()

    results = []
    for item in contacts_map.values():
        names_str = " / ".join(item["names"])
        accs_str = " | ".join(item["accounts"])
        notes_str = " | ".join(item["notes"])
        blob = f"{item['phone']} {names_str} {accs_str} {notes_str}".lower()
        if qf and qf not in blob:
            continue
        results.append({
            "phone": item["phone"],
            "names": names_str,
            "accounts": accs_str,
            "notes": notes_str,
        })
    return results


def export_data_file(db_path, fmt: str = "json", query_filter: str = "") -> tuple[Path, str]:
    exp_dir = Path(db_path).resolve().parent / "exports"
    exp_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fmt_clean = (fmt or "json").strip().lower()
    rows = _collect_contacts(db_path, query_filter=query_filter)

    if fmt_clean == "csv":
        out_path = exp_dir / f"export_{stamp}.csv"
        with out_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=["phone", "names", "accounts", "notes"])
            writer.writeheader()
            writer.writerows(rows)
        label = "CSV"
    elif fmt_clean == "vcf":
        out_path = exp_dir / f"contacts_{stamp}.vcf"
        vcards = []
        for r in rows:
            primary_name = r["names"].split(" / ")[0] if r["names"] else r["phone"]
            lines = [
                "BEGIN:VCARD",
                "VERSION:3.0",
                f"FN:{_vcf_escape(primary_name)}",
                f"N:{_vcf_escape(primary_name)};;;;",
                f"TEL;TYPE=CELL:{_vcf_escape(r['phone'])}",
            ]
            extra_parts = []
            if r["names"]:
                extra_parts.append(f"الأسماء: {r['names']}")
            if r["accounts"]:
                extra_parts.append(f"الحسابات: {r['accounts']}")
            if r["notes"]:
                extra_parts.append(f"ملاحظات: {r['notes']}")
            if extra_parts:
                lines.append(f"NOTE:{_vcf_escape(' | '.join(extra_parts))}")
            lines.append("END:VCARD")
            vcards.append("\n".join(lines))
        out_path.write_text("\n".join(vcards) + ("\n" if vcards else ""), encoding="utf-8")
        label = "VCF"
    else:
        out_path = exp_dir / f"export_{stamp}.json"
        out_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        label = "JSON"

    caption = (
        f"📤 <b>تم تصدير البيانات ({label})</b>\n"
        f"▫️ <b>عدد العناصر:</b> <code>{len(rows)}</code>\n"
        f"▫️ <b>اسم الملف:</b> <code>{html.escape(out_path.name)}</code>"
    )
    return out_path, caption


def import_any_text_file(db_path, filename: str, content: str, link_name_fn=None) -> list[tuple[str, str]]:
    """يستورد جهات اتصال أو سجلات من ملف .vcf أو .csv أو .json."""
    fname = (filename or "").lower().strip()
    imported: list[tuple[str, str]] = []

    def save_pair(nm: str, ph: str, src_tag: str):
        p_clean = re.sub(r"[^+0-9]", "", str(ph or "").strip())
        digits = "".join(ch for ch in p_clean if ch.isdigit())
        if len(digits) < 5:
            return
        name_clean = (nm or "بدون اسم").strip()
        if callable(link_name_fn):
            link_name_fn(p_clean, name_clean, src_tag)
        imported.append((name_clean, p_clean))

    if fname.endswith(".vcf"):
        cur_name = ""
        cur_phones = []

        def flush_card():
            nonlocal cur_name, cur_phones
            for ph in cur_phones:
                save_pair(cur_name, ph, f"VCF:{filename}")
            cur_name = ""
            cur_phones = []

        for raw in (content or "").splitlines():
            line = raw.strip()
            if not line:
                continue
            up = line.upper()
            if up.startswith("BEGIN:VCARD"):
                flush_card()
            elif up.startswith("FN:") or up.startswith("FN;"):
                cur_name = line.split(":", 1)[1].strip()
            elif not cur_name and (up.startswith("N:") or up.startswith("N;")):
                parts = [x.strip() for x in line.split(":", 1)[1].split(";") if x.strip()]
                cur_name = " ".join(parts)
            elif up.startswith("TEL") and ":" in line:
                cur_phones.append(line.split(":", 1)[1].strip())
            elif up.startswith("END:VCARD"):
                flush_card()
        flush_card()
        return imported

    if fname.endswith(".csv"):
        reader = csv.DictReader((content or "").splitlines())
        for row in reader:
            low = {str(k).strip().lower(): (v or "").strip() for k, v in row.items() if k}
            ph = low.get("phone") or low.get("number") or low.get("tel") or ""
            nm = low.get("name") or low.get("names") or low.get("full_name") or "بدون اسم"
            save_pair(nm, ph, f"CSV:{filename}")
        return imported

    if fname.endswith(".json"):
        data = json.loads(content or "[]")
        if isinstance(data, dict):
            data = data.get("items") or data.get("records") or [data]
        if isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                ph = item.get("phone") or item.get("number") or ""
                nm = item.get("name") or item.get("names") or "بدون اسم"
                if isinstance(nm, list):
                    nm = nm[0] if nm else "بدون اسم"
                save_pair(str(nm), str(ph), f"JSON:{filename}")
        return imported

    return imported
