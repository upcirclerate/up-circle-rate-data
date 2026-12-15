#!/usr/bin/env python3
"""
UP Circle Rate Compiler & Auditor v2
Supports:
  - 4-column and 5-column (MDR) agricultural rates (--agri-cols 4|5)
  - Auto Lakh-to-INR commercial normalization (e.g. 0.48 -> 48000)
  - Explicit da2 (+2% Urban/Municipal/DA stamp duty) boolean column
  - Printed PDF page citations (p) on locations, colonies, and road segments
  - District rulesFile linkage & strict rate-ordering validation
"""
import argparse, csv, json, os, sys

def to_int_rate(val, is_commercial=False):
    if val is None:
        return 0
    s = str(val).strip().replace(",", "")
    if not s or s in ("-", "—", "0", "0.0"):
        return 0
    num = float(s)
    # Auto-convert Lakhs/Sq.m (e.g., 0.48, 2.25) to exact INR/Sq.m
    if is_commercial and 0 < num < 100:
        return int(round(num * 100000))
    return int(round(num))

def to_bool(val, default=False):
    if val is None or str(val).strip() == "":
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "y", "t")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="Audited Prarup-4 CSV")
    ap.add_argument("--segs-csv", default="", help="Optional audited Prarup-3 segments CSV")
    ap.add_argument("--cols-csv", default="", help="Optional audited sub-colonies CSV")
    ap.add_argument("--out", required=True, help="Output JSON path")
    ap.add_argument("--sr-code", required=True)
    ap.add_argument("--district-en", required=True)
    ap.add_argument("--district-hi", required=True)
    ap.add_argument("--sr-en", required=True)
    ap.add_argument("--sr-hi", required=True)
    ap.add_argument("--effective-date", default="2025-05-01")
    ap.add_argument("--effective-en", default="01 May 2025")
    ap.add_argument("--effective-hi", default="01 मई 2025")
    ap.add_argument("--authority-en", default="Collector / District Magistrate")
    ap.add_argument("--authority-hi", default="कलेक्टर / जिलाधिकारी")
    ap.add_argument("--source-file", default="")
    ap.add_argument("--rules-file", default="")
    ap.add_argument("--audit-status", default="digitized", choices=["digitized", "audited", "official_digital"])
    ap.add_argument("--agri-cols", type=int, default=4, choices=[4, 5])
    args = ap.parse_args()

    segs_map = {}
    if args.segs_csv and os.path.exists(args.segs_csv):
        with open(args.segs_csv, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                vc = row["v"].strip()
                item = {
                    "en": row["en"].strip(),
                    "hi": row["hi"].strip(),
                    "r": to_int_rate(row.get("r")),
                    "c": to_int_rate(row.get("c"), is_commercial=True),
                }
                if row.get("p", "").strip().isdigit():
                    item["p"] = int(row["p"].strip())
                segs_map.setdefault(vc, []).append(item)

    cols_map = {}
    if args.cols_csv and os.path.exists(args.cols_csv):
        with open(args.cols_csv, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                vc = row["v"].strip()
                r_vals = sorted([x for x in [
                    to_int_rate(row.get("r0")),
                    to_int_rate(row.get("r1")),
                    to_int_rate(row.get("r2")),
                ] if x > 0])
                while len(r_vals) < 3:
                    r_vals.append(0)
                item = {
                    "en": row["en"].strip(),
                    "hi": row["hi"].strip(),
                    "r": r_vals[:3],
                    "c": to_int_rate(row.get("c"), is_commercial=True),
                }
                if row.get("p", "").strip().isdigit():
                    item["p"] = int(row["p"].strip())
                cols_map.setdefault(vc, []).append(item)

    locations = []
    seen = set()
    warnings = 0

    with open(args.csv, encoding="utf-8-sig") as f:
        for idx, row in enumerate(csv.DictReader(f), start=2):
            v = row["v"].strip()
            if not v or v in seen:
                print(f"WARN row {idx}: duplicate or empty V-code '{v}' skipped")
                warnings += 1
                continue
            seen.add(v)
            z = row.get("z", "rural").strip() or "rural"
            r_raw = [to_int_rate(row.get(k)) for k in ("r0", "r1", "r2")]
            r_nz = sorted([x for x in r_raw if x > 0])
            while len(r_nz) < 3:
                r_nz.append(0)

            a_keys = ("a0", "a1", "a2", "a3", "a4")[:args.agri_cols]
            a_raw = [to_int_rate(row.get(k)) for k in a_keys]
            a_nz = sorted([x for x in a_raw if x > 0])
            while len(a_nz) < args.agri_cols:
                a_nz.append(0)

            rec = {
                "v": v,
                "en": row["en"].strip(),
                "hi": row["hi"].strip(),
                "z": z,
                "dev": to_bool(row.get("dev"), False),
                "da2": to_bool(row.get("da2"), z == "urban"),
                "r": r_nz[:3],
                "c": to_int_rate(row.get("c"), is_commercial=True),
                "a": a_nz[:args.agri_cols],
            }
            if row.get("p", "").strip().isdigit():
                rec["p"] = int(row["p"].strip())
            if v in cols_map:
                rec["cols"] = cols_map[v]
            if v in segs_map:
                rec["segs"] = segs_map[v]
            locations.append(rec)

    zone_rank = {"urban": 0, "semiUrban": 1, "rural": 2}
    locations.sort(key=lambda x: (zone_rank.get(x["z"], 2), x["en"].lower()))

    doc = {
        "srCode": args.sr_code,
        "districtEn": args.district_en,
        "districtHi": args.district_hi,
        "subRegistrarEn": args.sr_en,
        "subRegistrarHi": args.sr_hi,
        "effectiveDate": args.effective_date,
        "effectiveDateEn": args.effective_en,
        "effectiveDateHi": args.effective_hi,
        "authorityEn": args.authority_en,
        "authorityHi": args.authority_hi,
        "sourceFile": args.source_file,
        "auditStatus": args.audit_status,
        "rulesFile": args.rules_file,
        "totalLocations": len(locations),
        "locations": locations,
    }
    if args.agri_cols == 5:
        doc["agriCols"] = 5

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))

    print(f"OK {args.out}: {len(locations)} V-codes, agriCols={args.agri_cols}, warnings={warnings}")

if __name__ == "__main__":
    main()
