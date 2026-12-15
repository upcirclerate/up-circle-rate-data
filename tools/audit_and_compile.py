#!/usr/bin/env python3
"""
Audit reviewed Prarup-4 & Prarup-3 CSV files, generate a visual HTML Audit Report,
compile the compact JSON for the UP Circle Rate Flutter app, and optionally update up_catalog.json.
"""
import argparse
import csv
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

CONSONANTS = {
    'क':'k','ख':'kh','ग':'g','घ':'gh','ङ':'ng',
    'च':'ch','छ':'chh','ज':'j','झ':'jh','ञ':'ny',
    'ट':'t','ठ':'th','ड':'d','ढ':'dh','ण':'n',
    'त':'t','थ':'th','द':'d','ध':'dh','न':'n',
    'प':'p','फ':'ph','ब':'b','भ':'bh','म':'m',
    'य':'y','र':'r','ल':'l','व':'v','श':'sh','ष':'sh','स':'s','ह':'h',
    'क़':'q','ख़':'kh','ग़':'gh','ज़':'z','ड़':'d','ढ़':'dh','फ़':'f',
}
VOWELS = {'अ':'a','आ':'aa','इ':'i','ई':'ee','उ':'u','ऊ':'oo','ऋ':'ri','ए':'e','ऐ':'ai','ओ':'o','औ':'au'}
MATRAS = {'ा':'a','ि':'i','ी':'i','ु':'u','ू':'oo','ृ':'ri','े':'e','ै':'ai','ो':'o','ौ':'au','ं':'n','ँ':'n','ः':'h'}
HALANT = '्'

OVERRIDES = {
    'सहारनपुर':'Saharanpur','देवबन्द':'Deoband','बेहट':'Behat','नकुड़':'Nakur','नकुड':'Nakur',
    'रामपुर':'Rampur','मनिहारान':'Maniharan','सदर':'Sadar','गंगोह':'Gangoh','सरसावा':'Sarsawa',
    'नागल':'Nagal','छुटमलपुर':'Chhutmalpur','मुजफफराबाद':'Muzaffarabad','मुजफ्फराबाद':'Muzaffarabad',
    'उर्फ':'urf','मजरा':'Majra','म०':'Majra','कलां':'Kalan','कला':'Kalan','खुर्द':'Khurd',
    'अह०':'Ahatmal','अ०':'Ahatmal','अहतमाल':'Ahatmal','अहत':'Ahatmal',
    'मु०':'Mustahkam','मुस्त०':'Mustahkam','मुस्तहकम':'Mustahkam','मुस०':'Mustahkam',
    'अन्दर':'Andar','हदूद':'Hudud','बैरून':'Bairun','माफी':'Mafi','खास':'Khas',
    'कदीम':'Kadeem','जदीद':'Jadeed','ग्रन्ट':'Grant','पूर्वी':'Purvi','पश्चिमी':'Pashchimi',
    'उत्तरी':'Uttari','दक्षिणी':'Dakshini','मध्य':'Madhya','कॉलोनी':'Colony','कालोनी':'Colony',
    'कालौनी':'Colony','विहार':'Vihar','नगर':'Nagar','चौक':'Chowk','रोड':'Road','मार्ग':'Marg',
    'बाजार':'Bazar','बस्ती':'Basti','गली':'Gali','मन्दिर':'Mandir','मस्जिद':'Masjid',
    'फाटक':'Fatak','स्टैण्ड':'Stand','स्टेशन':'Station','हाईवे':'Highway','बैंक':'Bank',
    'कॉलेज':'College','कालेज':'College','स्कूल':'School','मन्डी':'Mandi','मण्डी':'Mandi',
    'थाना':'Thana','ब्लाक':'Block','पुल':'Pul','नदी':'Nadi','से':'to','तक':'',
    'अकबरपुर':'Akbarpur','अब्दुल्लापुर':'Abdullapur','इब्राहिमपुर':'Ibrahimpur',
    'सलेमपुर':'Salempur','सुल्तानपुर':'Sultanpur','सिकन्दरपुर':'Sikandarpur',
    'शहजादपुर':'Shahzadpur','मुरादपुर':'Muradpur','भगवानपुर':'Bhagwanpur',
    'धर्मपुर':'Dharampur','ताजपुर':'Tajpur','जैनपुर':'Jainpur','महमूदपुर':'Mahmudpur',
    'बेगमपुर':'Begumpur','बहादरपुर':'Bahadurpur','कासिमपुर':'Qasimpur','अहमदपुर':'Ahmadpur',
    'फरीदपुर':'Faridpur','अलीपुरा':'Alipura','अशरफपुर':'Ashrafpur','दौलतपुर':'Daulatpur',
    'निजामपुर':'Nizampur','नन्दनपुर':'Nandanpur','फतेहपुर':'Fatehpur','शाहपुर':'Shahpur',
    'मनोहरपुर':'Manoharpur','रसूलपुर':'Rasulpur','शेरपुर':'Sherpur','मीरपुर':'Mirpur',
    'नगला':'Nagla','खेडी':'Kheri','खेडा':'Kheda','माजरी':'Majri','गुर्जर':'Gurjar',
    'कायस्थ':'Kayasth','जट्ट':'Jatt','बांस':'Bans','गढ़':'Garh','गढ':'Garh','चक':'Chak',
}

MONTHS_HI = {
    1: "जनवरी", 2: "फरवरी", 3: "मार्च", 4: "अप्रैल", 5: "मई", 6: "जून",
    7: "जुलाई", 8: "अगस्त", 9: "सितम्बर", 10: "अक्टूबर", 11: "नवम्बर", 12: "दिसम्बर",
}


def hi_word_to_en(word: str) -> str:
    clean = word.strip()
    if not clean:
        return ""
    if clean in OVERRIDES:
        return OVERRIDES[clean]
    if all(ord(c) < 128 for c in clean):
        return clean
    out = []
    n = len(clean)
    i = 0
    while i < n:
        ch = clean[i]
        if ch in VOWELS:
            out.append(VOWELS[ch]); i += 1
        elif ch in CONSONANTS:
            base = CONSONANTS[ch]
            nxt = clean[i + 1] if i + 1 < n else ""
            if nxt == HALANT:
                out.append(base); i += 2
            elif nxt in MATRAS:
                out.append(base + MATRAS[nxt]); i += 2
                if i < n and clean[i] in ("ं", "ँ"):
                    out.append("n"); i += 1
            else:
                out.append(base if i == n - 1 else base + "a"); i += 1
        elif ch in MATRAS:
            out.append(MATRAS[ch]); i += 1
        elif ch == "०":
            out.append("."); i += 1
        elif ch in "()/-,.0123456789":
            out.append(ch); i += 1
        else:
            i += 1
    res = re.sub(r"aa+", "a", "".join(out))
    res = re.sub(r"apur$", "pur", res)
    res = re.sub(r"agarh$", "garh", res)
    return (res[0].upper() + res[1:]) if res else ""


def hi_to_en(text: str) -> str:
    tokens = re.split(r"(\s+|[/()])", text)
    s = "".join(t if (not t or t.isspace() or t in "/()") else hi_word_to_en(t) for t in tokens)
    return re.sub(r"\s+", " ", s).strip()


def to_int(val, default=0) -> int:
    s = str(val or "").strip().replace(",", "")
    if not s:
        return default
    try:
        return int(round(float(s)))
    except ValueError:
        return default


def clean_vcode(raw: str) -> str:
    s = re.sub(r"[^0-9A-Za-z]", "", str(raw or "").strip())
    if s.isdigit() and len(s) < 4:
        return s.zfill(4)
    return s


def norm_zone(raw: str) -> str:
    s = str(raw or "").strip().lower()
    if s in ("urban", "नगरीय"):
        return "urban"
    if s in ("semiurban", "semi-urban", "semi_urban", "अर्धनगरीय", "अर्ध-नगरीय", "अर्द्धनगरीय"):
        return "semiUrban"
    return "rural"


def format_dates(iso_date: str) -> tuple[str, str]:
    d = dt.date.fromisoformat(iso_date)
    en = d.strftime("%d %b %Y")
    hi = f"{d.day:02d} {MONTHS_HI[d.month]} {d.year}"
    return en, hi


def write_html_report(report_path: Path, title: str, issues: list[dict], locations: list[dict]) -> None:
    err_count = sum(1 for x in issues if x["level"] == "ERROR")
    warn_count = sum(1 for x in issues if x["level"] == "WARN")

    issue_rows = []
    for item in issues:
        bg = "#ffebee" if item["level"] == "ERROR" else "#fff8e1"
        issue_rows.append(
            f"<tr style='background:{bg}'>"
            f"<td><b>{html.escape(item['level'])}</b></td>"
            f"<td>Page {item['page']}</td>"
            f"<td>{html.escape(item['v_code'])}</td>"
            f"<td>{html.escape(item['name'])}</td>"
            f"<td>{html.escape(item['message'])}</td></tr>"
        )

    loc_rows = []
    for loc in locations:
        p_str = str(loc.get("p", "-"))
        r = loc["r"]
        a = loc["a"]
        loc_rows.append(
            f"<tr><td>{p_str}</td><td>{html.escape(loc['v'])}</td>"
            f"<td>{html.escape(loc['hi'])}<br><small>{html.escape(loc['en'])}</small></td>"
            f"<td>{loc['z']}{' (dev)' if loc['dev'] else ''}</td>"
            f"<td>{r[0]} / {r[1]} / {r[2]}</td><td>{loc['c']}</td>"
            f"<td>{a[0]} / {a[1]} / {a[2]} / {a[3]}</td>"
            f"<td>{len(loc.get('cols', []))} / {len(loc.get('segs', []))}</td></tr>"
        )

    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Audit: {html.escape(title)}</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:1180px;margin:24px auto;padding:0 16px;color:#1b1b1b}}
table{{border-collapse:collapse;width:100%;margin:14px 0;font-size:13px}}
th,td{{border:1px solid #d0d7de;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f3f6f4}}
.pill{{display:inline-block;padding:4px 10px;border-radius:12px;font-weight:700;margin-right:8px}}
</style></head><body>
<h1>Circle Rate Audit Report — {html.escape(title)}</h1>
<p>
  <span class="pill" style="background:#e8f5e9;color:#1b5e20">Locations: {len(locations)}</span>
  <span class="pill" style="background:#ffebee;color:#b71c1c">Errors: {err_count}</span>
  <span class="pill" style="background:#fff8e1;color:#e65100">Warnings: {warn_count}</span>
</p>
<h2>1. Flagged Rows to Check Against Signed PDF ({len(issues)})</h2>
{("<p><b>No issues flagged!</b> Spot-check a few major towns/highways and mark status as <code>audited</code>.</p>" if not issues else "<table><thead><tr><th>Level</th><th>PDF Page</th><th>V-Code</th><th>Location</th><th>Issue</th></tr></thead><tbody>" + "".join(issue_rows) + "</tbody></table>")}
<h2>2. Compiled Locations Preview ({len(locations)})</h2>
<table><thead><tr><th>Page</th><th>V-Code</th><th>Name (HI / EN)</th><th>Zone</th><th>Res (0-6 / 6-15 / 15+)</th><th>Com Shop</th><th>Agri (Gen / VDR / ODR / NH)</th><th>Cols / Segs</th></tr></thead>
<tbody>{"".join(loc_rows)}</tbody></table>
</body></html>"""
    report_path.write_text(doc, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit UP Circle Rate CSVs and compile app JSON.")
    parser.add_argument("--prarup4", required=True, help="Path to Prarup-4 CSV")
    parser.add_argument("--prarup3", default="", help="Optional path to Prarup-3 road segments CSV")
    parser.add_argument("--district-code", required=True, help="Short district code, e.g. sre")
    parser.add_argument("--district-en", default="Saharanpur")
    parser.add_argument("--district-hi", default="सहारनपुर")
    parser.add_argument("--sr-code", required=True, help="Official IGRS Sub-Registrar code, e.g. 310")
    parser.add_argument("--office-en", required=True, help="Sub-Registrar name in English, e.g. Nakur")
    parser.add_argument("--office-hi", required=True, help="Sub-Registrar name in Hindi, e.g. नकुड़")
    parser.add_argument("--effective-date", required=True, help="ISO date YYYY-MM-DD, e.g. 2025-05-01")
    parser.add_argument("--authority-en", default="Collector, Saharanpur (Order dt. 29 Apr 2025)")
    parser.add_argument("--authority-hi", default="कलेक्टर, सहारनपुर (आदेश दिनांक 29 अप्रैल 2025)")
    parser.add_argument("--source-file", default="", help="Original IGRS PDF filename")
    parser.add_argument("--audit-status", choices=["digitized", "audited", "official_digital"], default="digitized")
    parser.add_argument("--update-catalog", action="store_true", help="Also update up_catalog.json")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    p4_path = Path(args.prarup4)
    if not p4_path.exists():
        print(f"ERROR: Prarup-4 CSV not found: {p4_path}", file=sys.stderr)
        sys.exit(1)

    issues: list[dict] = []
    by_vcode: dict[str, dict] = {}
    colonies_by_v: dict[str, list[dict]] = {}
    prev_serial = 0

    with p4_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row_num, row in enumerate(csv.DictReader(f), start=2):
            page = to_int(row.get("pdf_page"), 0)
            serial = to_int(row.get("serial"), 0)
            v = clean_vcode(row.get("v_code", ""))
            hi = str(row.get("name_hi", "")).strip()
            sub = str(row.get("sub_colony_hi", "")).strip()
            z = norm_zone(row.get("zone", "rural"))
            dev = to_int(row.get("dev"), 0) == 1
            r = [to_int(row.get("res_0_6")), to_int(row.get("res_6_15")), to_int(row.get("res_15p"))]
            c = to_int(row.get("com_shop"))
            a = [to_int(row.get("agri_gen")), to_int(row.get("agri_vdr")), to_int(row.get("agri_odr")), to_int(row.get("agri_nh"))]
            notes = str(row.get("notes", "")).strip()

            if not v or not hi:
                issues.append({"level": "ERROR", "page": page, "v_code": v or f"Row {row_num}", "name": hi or "(blank)", "message": "Missing V-Code or Hindi name."})
                continue

            if serial > 0 and prev_serial > 0 and serial > prev_serial + 1:
                issues.append({"level": "WARN", "page": page, "v_code": v, "name": hi, "message": f"Serial jump from {prev_serial} to {serial} (check for skipped row)."})
            if serial > 0:
                prev_serial = serial

            if notes:
                issues.append({"level": "WARN", "page": page, "v_code": v, "name": f"{hi} {sub}".strip(), "message": f"Extractor note: {notes}"})

            # Rate monotonicity & range checks
            non_zero_r = [x for x in r if x > 0]
            if non_zero_r != sorted(non_zero_r):
                issues.append({"level": "ERROR", "page": page, "v_code": v, "name": f"{hi} {sub}".strip(), "message": f"Residential road rates out of order: {r}"})
            if any(x < 500 or x > 120000 for x in non_zero_r):
                issues.append({"level": "WARN", "page": page, "v_code": v, "name": f"{hi} {sub}".strip(), "message": f"Unusual residential rate: {r}"})
            if c > 0 and (c < 4000 or c > 300000):
                issues.append({"level": "WARN", "page": page, "v_code": v, "name": f"{hi} {sub}".strip(), "message": f"Unusual commercial rate: {c}"})
            if c > 0 and non_zero_r and c < non_zero_r[0]:
                issues.append({"level": "WARN", "page": page, "v_code": v, "name": f"{hi} {sub}".strip(), "message": f"Commercial ({c}) is lower than residential ({non_zero_r[0]})."})

            non_zero_a = [x for x in a if x > 0]
            if non_zero_a != sorted(non_zero_a):
                issues.append({"level": "ERROR", "page": page, "v_code": v, "name": f"{hi} {sub}".strip(), "message": f"Agricultural rates out of order: {a}"})
            if any(x < 10 or x > 600 for x in non_zero_a):
                issues.append({"level": "WARN", "page": page, "v_code": v, "name": f"{hi} {sub}".strip(), "message": f"Unusual agricultural Lakh/Ha rate: {a}"})

            if sub:
                col_entry = {"en": hi_to_en(sub), "hi": sub, "r": r, "c": c}
                if page > 0:
                    col_entry["p"] = page
                colonies_by_v.setdefault(v, []).append(col_entry)
                if v not in by_vcode:
                    by_vcode[v] = {"v": v, "en": hi_to_en(hi), "hi": hi, "z": z, "dev": dev, "p": page, "r": r, "c": c, "a": a}
            else:
                if v in by_vcode:
                    # Treat duplicate V-code with different label as a sub-entry
                    col_entry = {"en": hi_to_en(hi), "hi": hi, "r": r, "c": c}
                    if page > 0:
                        col_entry["p"] = page
                    colonies_by_v.setdefault(v, []).append(col_entry)
                else:
                    rec = {"v": v, "en": hi_to_en(hi), "hi": hi, "z": z, "dev": dev, "r": r, "c": c, "a": a}
                    if page > 0:
                        rec["p"] = page
                    by_vcode[v] = rec

    # Attach Prarup-3 main road segments if provided
    segs_by_v: dict[str, list[dict]] = {}
    if args.prarup3:
        p3_path = Path(args.prarup3)
        if not p3_path.exists():
            print(f"ERROR: Prarup-3 CSV not found: {p3_path}", file=sys.stderr)
            sys.exit(1)
        with p3_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                page = to_int(row.get("pdf_page"), 0)
                raw_v = str(row.get("v_code", "")).strip()
                seg_hi = str(row.get("segment_hi", "")).strip()
                res_r = to_int(row.get("res_rate"))
                com_r = to_int(row.get("com_rate"))
                notes = str(row.get("notes", "")).strip()
                if not raw_v or not seg_hi:
                    continue
                for piece in re.split(r"[/,&\s]+", raw_v):
                    vc = clean_vcode(piece)
                    if not vc:
                        continue
                    if vc not in by_vcode:
                        issues.append({"level": "WARN", "page": page, "v_code": vc, "name": seg_hi, "message": "Prarup-3 V-Code not found in Prarup-4."})
                        continue
                    if notes:
                        issues.append({"level": "WARN", "page": page, "v_code": vc, "name": seg_hi, "message": f"Prarup-3 note: {notes}"})
                    seg_obj = {"en": hi_to_en(seg_hi), "hi": seg_hi, "r": res_r, "c": com_r}
                    if page > 0:
                        seg_obj["p"] = page
                    segs_by_v.setdefault(vc, []).append(seg_obj)

    locations = []
    for v, rec in by_vcode.items():
        if v in colonies_by_v:
            rec["cols"] = colonies_by_v[v]
        if v in segs_by_v:
            rec["segs"] = segs_by_v[v]
        locations.append(rec)

    zone_rank = {"urban": 0, "semiUrban": 1, "rural": 2}
    locations.sort(key=lambda x: (zone_rank.get(x["z"], 2), x["en"].lower()))

    eff_en, eff_hi = format_dates(args.effective_date)
    year = args.effective_date.split("-")[0]
    slug = re.sub(r"[^a-z0-9]+", "_", args.office_en.lower()).strip("_")

    out_dir = repo_root / args.district_code
    out_dir.mkdir(parents=True, exist_ok=True)
    json_name = f"sr_{args.sr_code}_{slug}_{year}.json"
    json_path = out_dir / json_name

    payload = {
        "srCode": args.sr_code,
        "districtEn": args.district_en,
        "districtHi": args.district_hi,
        "subRegistrarEn": args.office_en,
        "subRegistrarHi": args.office_hi,
        "effectiveDate": args.effective_date,
        "effectiveDateEn": eff_en,
        "effectiveDateHi": eff_hi,
        "authorityEn": args.authority_en,
        "authorityHi": args.authority_hi,
        "sourceFile": args.source_file or p4_path.name,
        "auditStatus": args.audit_status,
        "totalLocations": len(locations),
        "locations": locations,
    }

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    report_path = repo_root / "work" / f"sr_{args.sr_code}_{slug}_audit.html"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    write_html_report(report_path, f"{args.office_en} ({args.district_en})", issues, locations)

    err_count = sum(1 for x in issues if x["level"] == "ERROR")
    warn_count = sum(1 for x in issues if x["level"] == "WARN")
    print(f"Compiled JSON: {json_path} ({json_path.stat().st_size / 1024:.1f} KB, {len(locations)} locations)")
    print(f"Audit Report : {report_path} ({err_count} errors, {warn_count} warnings)")

    if args.update_catalog:
        if err_count > 0:
            print("WARNING: Catalog NOT updated because audit found ERROR rows. Fix them in CSV and re-run.")
            sys.exit(2)
        cat_path = repo_root / "up_catalog.json"
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
        dist = next((d for d in catalog["districts"] if d["code"] == args.district_code), None)
        if dist is None:
            dist = {"code": args.district_code, "en": args.district_en, "hi": args.district_hi, "offices": []}
            catalog["districts"].append(dist)

        remote_rel = f"{args.district_code}/{json_name}"
        office = next((o for o in dist["offices"] if o["srCode"] == args.sr_code), None)
        if office is None:
            office = {
                "srCode": args.sr_code,
                "en": args.office_en,
                "hi": args.office_hi,
                "effectiveDate": args.effective_date,
                "effectiveDateEn": eff_en,
                "effectiveDateHi": eff_hi,
                "dataVersion": 1,
                "auditStatus": args.audit_status,
                "asset": "",
                "remotePath": remote_rel,
            }
            dist["offices"].append(office)
        else:
            office["en"] = args.office_en
            office["hi"] = args.office_hi
            office["effectiveDate"] = args.effective_date
            office["effectiveDateEn"] = eff_en
            office["effectiveDateHi"] = eff_hi
            office["auditStatus"] = args.audit_status
            office["remotePath"] = remote_rel
            office["dataVersion"] = int(office.get("dataVersion", 0)) + 1

        catalog["catalogVersion"] = int(catalog.get("catalogVersion", 1)) + 1
        catalog["updatedAt"] = dt.date.today().isoformat()
        cat_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Updated up_catalog.json -> catalogVersion={catalog['catalogVersion']}, SR {args.sr_code} dataVersion={office['dataVersion']}")


if __name__ == "__main__":
    main()
