#!/usr/bin/env python3
"""
Extract scanned Uttar Pradesh IGRS Circle Rate PDF tables (Prarup-4 & Prarup-3)
into LibreOffice-friendly CSV files with exact PDF page numbers.
"""
import argparse
import csv
import io
import json
import os
import sys
import time
from pathlib import Path
from pypdf import PdfReader, PdfWriter
from google import genai
from google.genai import types

KEY_FILE = Path.home() / ".config" / "up_circle_rate" / "gemini_api_key"

PRARUP4_HEADERS = [
    "pdf_page", "serial", "v_code", "name_hi", "sub_colony_hi",
    "zone", "dev", "res_0_6", "res_6_15", "res_15p", "com_shop",
    "agri_gen", "agri_vdr", "agri_odr", "agri_nh", "notes",
]

PRARUP3_HEADERS = [
    "pdf_page", "serial", "v_code", "village_hi", "segment_hi",
    "res_rate", "com_rate", "notes",
]

PRARUP4_PROMPT = """You are a strict Uttar Pradesh Stamp & Registration data entry auditor.
Extract EVERY single row from the Prarup-4 (प्रारूप-4 / प्रारूप-2 व 4) circle rate table in this PDF chunk.
The PDF pages in this chunk correspond to exact original PDF page numbers: {page_list}.

Return ONLY valid JSON matching this exact structure:
{{
  "rows": [
    {{
      "pdf_page": 22,
      "serial": "1",
      "v_code": "1001",
      "name_hi": "राजस्व ग्राम या मौहल्ले का मुख्य नाम",
      "sub_colony_hi": "",
      "zone": "rural",
      "dev": 0,
      "res_0_6": 2000,
      "res_6_15": 2500,
      "res_15p": 0,
      "com_shop": 9400,
      "agri_gen": 55,
      "agri_vdr": 67,
      "agri_odr": 83,
      "agri_nh": 0,
      "notes": ""
    }}
  ]
}}

STRICT RULES:
1. Never skip a row. Extract every serial number shown on these pages.
2. v_code: Keep all 4 digits (e.g. "0001", "1023").
3. If a row specifies a sub-colony/pocket in brackets like "नूरपुर अन्दर हदूद (अशोक विहार)", put "नूरपुर अन्दर हदूद" in name_hi and "अशोक विहार" in sub_colony_hi. Otherwise leave sub_colony_hi as "".
4. zone must be one of: "urban" (नगरीय), "semiUrban" (अर्धनगरीय / अर्ध-नगरीय), or "rural" (ग्रामीण / विकासशील).
5. dev: 1 if श्रेणी column says "विकासशील", else 0.
6. Residential/Non-Agri rates (₹/Sq.m): res_0_6 (0-6m road), res_6_15 (6-15m road), res_15p (>15m road). Use 0 if blank.
7. com_shop: Single shop/commercial land rate (₹/Sq.m). Use 0 if blank.
8. Agricultural rates (₹ Lakh/Hectare): Watch column headers carefully! Put the lowest/general land rate in agri_gen, link/pakka/VDR in agri_vdr, district/ODR/bypass in agri_odr, and national/state highway NH/SH in agri_nh. Use 0 for blank columns.
9. If any digit is blurry or uncertain in the scan, put your best reading AND write "CHECK SCAN" in notes.
"""

PRARUP3_PROMPT = """You are a strict Uttar Pradesh Stamp & Registration data entry auditor.
Extract EVERY single road segment row from the Prarup-3 (प्रारूप-3 मुख्य मार्ग / रोड सेगमेन्ट) table in this PDF chunk.
The PDF pages in this chunk correspond to exact original PDF page numbers: {page_list}.

Return ONLY valid JSON matching this exact structure:
{{
  "rows": [
    {{
      "pdf_page": 13,
      "serial": "1",
      "v_code": "0030",
      "village_hi": "लहसवाडा",
      "segment_hi": "डाक बंगले से सुभाष चौक तक",
      "res_rate": 27000,
      "com_rate": 113000,
      "notes": ""
    }}
  ]
}}

STRICT RULES:
1. If one road segment applies to multiple villages/V-codes listed underneath it, output one separate row per village repeating segment_hi.
2. Keep slash-separated V-codes if printed together (e.g. "1003/1186").
3. res_rate = अकृषक भूमि की प्रतिवर्ग मीटर दर; com_rate = एकल दुकान/वाणिज्यिक दर. Use integers only (0 if blank).
4. If any number is blurry in the scan, write "CHECK SCAN" in notes.
"""


def load_api_key() -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    if KEY_FILE.exists():
        key = KEY_FILE.read_text(encoding="utf-8").strip()
        if key:
            return key
    print(
        f"ERROR: Gemini API key not found.\n"
        f"Save your free Google AI Studio key in: {KEY_FILE}\n"
        f"Example:\n  mkdir -p ~/.config/up_circle_rate\n"
        f"  echo 'YOUR_KEY_HERE' > {KEY_FILE}\n"
        f"  chmod 600 {KEY_FILE}",
        file=sys.stderr,
    )
    sys.exit(1)


def parse_page_range(spec: str, total_pages: int) -> list[int]:
    pages = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start = max(1, int(start_s))
            end = min(total_pages, int(end_s))
            pages.update(range(start, end + 1))
        else:
            p = int(part)
            if 1 <= p <= total_pages:
                pages.add(p)
    return sorted(pages)


def build_chunk_pdf(reader: PdfReader, one_based_pages: list[int]) -> bytes:
    writer = PdfWriter()
    for p in one_based_pages:
        writer.add_page(reader.pages[p - 1])
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def extract_chunk(client: genai.Client, model: str, pdf_bytes: bytes, prompt: str) -> list[dict]:
    part = types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf")
    for attempt in range(1, 5):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=[part, prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.0,
                ),
            )
            data = json.loads(resp.text)
            rows = data.get("rows", [])
            if isinstance(rows, list):
                return rows
            return []
        except Exception as exc:
            msg = str(exc)
            if attempt < 4 and ("429" in msg or "RESOURCE_EXHAUSTED" in msg or "503" in msg):
                wait_s = attempt * 20
                print(f"  Rate limit / temporary error. Waiting {wait_s}s before retry {attempt+1}/4...")
                time.sleep(wait_s)
            else:
                raise
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract UP Circle Rate PDF pages to CSV.")
    parser.add_argument("pdf", help="Path to official IGRS UP PDF file")
    parser.add_argument("--mode", choices=["prarup4", "prarup3"], required=True, help="Table type to extract")
    parser.add_argument("--pages", required=True, help="1-based PDF page range, e.g. 22-42 or 13-21")
    parser.add_argument("--out", required=True, help="Output CSV path inside work/")
    parser.add_argument("--chunk-size", type=int, default=2, help="Pages per API call (default: 2 for max accuracy)")
    parser.add_argument("--delay", type=float, default=4.0, help="Seconds to pause between calls (default: 4.0)")
    parser.add_argument("--model", default="gemini-2.5-flash", help="Gemini model name")
    args = parser.parse_args()

    pdf_path = Path(args.pdf).expanduser()
    if not pdf_path.exists():
        print(f"ERROR: PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    reader = PdfReader(str(pdf_path))
    pages = parse_page_range(args.pages, len(reader.pages))
    if not pages:
        print("ERROR: No valid pages selected.", file=sys.stderr)
        sys.exit(1)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    headers = PRARUP4_HEADERS if args.mode == "prarup4" else PRARUP3_HEADERS
    template = PRARUP4_PROMPT if args.mode == "prarup4" else PRARUP3_PROMPT

    # Resume support: detect already-extracted pages in existing CSV
    done_pages: set[int] = set()
    file_exists = out_path.exists() and out_path.stat().st_size > 0
    if file_exists:
        with out_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    done_pages.add(int(str(row.get("pdf_page", "")).strip()))
                except ValueError:
                    pass
        if done_pages:
            print(f"Resuming: skipping already-extracted pages {sorted(done_pages)}")

    remaining = [p for p in pages if p not in done_pages]
    if not remaining:
        print("All requested pages are already extracted in", out_path)
        return

    client = genai.Client(api_key=load_api_key())
    print(f"Extracting {len(remaining)} pages ({remaining[0]}..{remaining[-1]}) from {pdf_path.name} [{args.mode}]...")

    mode_flag = "a" if file_exists else "w"
    total_written = 0
    with out_path.open(mode_flag, encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        if not file_exists:
            writer.writeheader()

        for i in range(0, len(remaining), args.chunk_size):
            batch = remaining[i : i + args.chunk_size]
            print(f"  Processing PDF pages {batch} ...", end=" ", flush=True)
            chunk_bytes = build_chunk_pdf(reader, batch)
            prompt = template.format(page_list=", ".join(str(p) for p in batch))
            rows = extract_chunk(client, args.model, chunk_bytes, prompt)
            for r in rows:
                if not r.get("pdf_page"):
                    r["pdf_page"] = batch[0]
                writer.writerow(r)
            f.flush()
            total_written += len(rows)
            print(f"{len(rows)} rows saved.")
            if i + args.chunk_size < len(remaining):
                time.sleep(args.delay)

    print(f"\nDone! Wrote {total_written} new rows to: {out_path}")
    print(f"Next step: Open {out_path} in LibreOffice Calc to check any 'CHECK SCAN' rows.")


if __name__ == "__main__":
    main()
