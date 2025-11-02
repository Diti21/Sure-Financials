

import os
import sys
import json
import re
from pathlib import Path
import pdfplumber
import fitz  # PyMuPDF
from PIL import Image
import pytesseract
import pandas as pd
from fuzzywuzzy import fuzz, process
from dateutil import parser as dateparser

# -----------------------
# CONFIGURATION
# -----------------------
ISSUERS = [
    {"name": "American Express", "keywords": ["american express", "amex"]},
    {"name": "Citi", "keywords": ["citibank", "citi", "citigroup"]},
    {"name": "U.S. Bank", "keywords": ["u.s. bank", "usbank.com", "u s bank", "us bank community card"]},
    {"name": "Chase", "keywords": ["chase", "jp morgan chase", "chase bank"]},
    {"name": "CFPB Sample", "keywords": ["cfpb", "consumer finance", "building blocks", "student handout"]},
    {"name": "ICICI Bank", "keywords": ["icici", "icici bank"]},
     {"name": "HDFC Bank", "keywords": ["hdfc", "hdfc bank"]},
]

DATE_PATTERNS = [
    r"\b\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}\b",
    r"\b\d{1,2}\s(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s\d{2,4}\b",
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s*\d{4}\b",
]

AMOUNT_PATTERN = r"(?:(?:USD|\$|INR|Rs\.?)\s*)?[-+]?[0-9]{1,3}(?:[,\s][0-9]{3})*(?:\.[0-9]{2})?"

FIELD_KEYWORDS = {
    "new_balance": ["new balance", "statement balance", "total balance", "amount due", "balance due"],
    "due_date": ["payment due date", "payment due", "due date", "please pay by"],
    "billing_period": ["billing period", "statement period", "period from", "opening date", "closing date"],
    "card_last4": ["card ending", "account ending", "card number", "ending in", "ending"],
}



# -----------------------
# UTILITIES
# -----------------------
def pdf_has_text_pdfplumber(path, min_chars=20):
    try:
        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) == 0:
                return False
            text = (pdf.pages[0].extract_text() or "").strip()
            return len(text) >= min_chars
    except Exception:
        return False


def extract_text_pdfplumber(path):
    texts = []
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            texts.append(p.extract_text() or "")
    return "\n".join(texts)


def extract_text_pymupdf(path):
    doc = fitz.open(path)
    txts = []
    for page in doc:
        txts.append(page.get_text("text"))
    doc.close()
    return "\n".join(txts)


def ocr_pdf(path, dpi=200):
    doc = fitz.open(path)
    pages_text = []
    for i in range(len(doc)):
        page = doc.load_page(i)
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        txt = pytesseract.image_to_string(img)
        pages_text.append(txt)
    doc.close()
    return "\n".join(pages_text)


def normalize_whitespace(text):
    return re.sub(r"\s+", " ", text).strip()


# -----------------------
# IMPROVED ISSUER DETECTION
# -----------------------
def find_best_issuer(text):
    ltext = text.lower()

    #  Exact keyword match (highest priority)
    for issuer in ISSUERS:
        for kw in issuer["keywords"]:
            if re.search(r"\b" + re.escape(kw) + r"\b", ltext):
                return {"name": issuer["name"], "score": 100}

    #  Context-specific fallback
    if "u.s. bank" in ltext or "usbank.com" in ltext:
        return {"name": "U.S. Bank", "score": 95}
    if "consumer finance" in ltext or "cfpb" in ltext:
        return {"name": "CFPB Sample", "score": 90}

    #  Fuzzy fallback
    choices = [i["name"] for i in ISSUERS]
    match, score = process.extractOne(ltext[:4000], choices, scorer=fuzz.partial_ratio)
    if score >= 60:
        return {"name": match, "score": score}

    return {"name": "Unknown", "score": 0}


# -----------------------
# FIELD HELPERS
# -----------------------
def find_date_candidates(text, max_candidates=10):
    found = []
    for pat in DATE_PATTERNS:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            val = m.group(0).strip()
            if val not in found:
                found.append(val)
                if len(found) >= max_candidates:
                    return found
    return found


def parse_date_string(s):
    try:
        s2 = s.replace("–", "-").replace("—", "-").strip()
        if re.search(r"[Xx]{2,}", s2):
            return s2
        dt = dateparser.parse(s2, dayfirst=False, fuzzy=True)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return s


def find_amount_candidates(text, max_candidates=20):
    candidates = []
    for m in re.finditer(AMOUNT_PATTERN, text):
        s = m.group(0).strip()
        if re.search(r"\d", s):
            candidates.append(s)
            if len(candidates) >= max_candidates:
                break
    return candidates


def clean_amount(s):
    if not s:
        return None
    s = s.replace("USD", "").replace("Rs.", "").replace("INR", "").replace("$", "").replace("€", "")
    s = s.replace(",", "").replace(" ", "").strip()
    if re.match(r"^-?\d+(\.\d+)?$", s):
        return s
    return s


# -----------------------
# FIELD EXTRACTION
# -----------------------
def extract_last4(text):
    m = re.search(r"(?:account|acct|card)[^\n\r]{0,30}([*Xx#\s]{2,}[\d]{4})", text, flags=re.IGNORECASE)
    if m:
        digits = re.search(r"(\d{4})", m.group(1))
        if digits:
            return digits.group(1)
    m = re.search(r"(?:ending in|ending with|ending|ending:|ending -)\s*[:#]?\s*(\d{4})\b", text, flags=re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"(?:\*{2,}[\s\-]?){1,}\s*(\d{4})\b", text)
    if m:
        return m.group(1)
    all4 = re.findall(r"\b(\d{4})\b", text[:2000])
    return all4[-1] if all4 else None


def extract_due_date(text):
    ltext = text.lower()
    for kw in FIELD_KEYWORDS["due_date"]:
        idx = ltext.find(kw)
        if idx != -1:
            ctx = text[max(0, idx - 150): idx + 150]
            dates = find_date_candidates(ctx)
            if dates:
                return parse_date_string(dates[0])
    dates = find_date_candidates(text[:2000])
    return parse_date_string(dates[0]) if dates else None


def extract_new_balance(text):
    ltext = text.lower()
    for kw in FIELD_KEYWORDS["new_balance"]:
        idx = ltext.find(kw)
        if idx != -1:
            ctx = text[max(0, idx - 120): idx + 120]
            ams = find_amount_candidates(ctx, max_candidates=5)
            if ams:
                return clean_amount(ams[0])
    m = re.search(r"(?:new balance|statement balance|balance due|amount due)[:\s\$]*(" + AMOUNT_PATTERN + ")", text, flags=re.IGNORECASE)
    if m:
        return clean_amount(m.group(1))
    ams = find_amount_candidates(text, max_candidates=50)
    return clean_amount(ams[0]) if ams else None


def extract_billing_period(text):
    ltext = text.lower()
    for kw in FIELD_KEYWORDS["billing_period"]:
        idx = ltext.find(kw)
        if idx != -1:
            ctx = text[max(0, idx - 200): idx + 200]
            dates = find_date_candidates(ctx, max_candidates=5)
            if len(dates) >= 2:
                return f"{parse_date_string(dates[0])} - {parse_date_string(dates[1])}"
    m = re.search(r"(" + DATE_PATTERNS[0] + r")\s*[-–—]\s*(" + DATE_PATTERNS[0] + r")", text)
    if m:
        return f"{parse_date_string(m.group(1))} - {parse_date_string(m.group(2))}"
    return None


# -----------------------
# MAIN PARSER
# -----------------------
def parse_pdf(path):
    meta = {"file": os.path.basename(path)}
    try:
        has_text = pdf_has_text_pdfplumber(path)
    except Exception:
        has_text = False

    text = extract_text_pdfplumber(path) if has_text else ocr_pdf(path)
    if not text.strip():
        raise RuntimeError("No text extracted")

    text_norm = normalize_whitespace(text)
    issuer = find_best_issuer(text_norm)
    meta["issuer"] = issuer["name"]

    meta.update({
        "card_last4": extract_last4(text_norm),
        "payment_due_date": extract_due_date(text_norm),
        "new_balance": extract_new_balance(text_norm),
        "billing_period": extract_billing_period(text_norm)
    })
    return meta


# -----------------------
# CLI / BATCH RUNNER
# -----------------------
def main(in_folder, out_folder):
    in_folder = Path(in_folder)
    out_folder = Path(out_folder)
    out_folder.mkdir(parents=True, exist_ok=True)
    results = []

    for pdf in sorted(in_folder.glob("*.pdf")):
        print("Processing:", pdf.name)
        try:
            r = parse_pdf(str(pdf))
            results.append(r)
            with open(out_folder / (pdf.stem + ".json"), "w", encoding="utf8") as f:
                json.dump(r, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print("  ERROR:", e)
            results.append({"file": pdf.name, "error": str(e)})

    df = pd.DataFrame(results)
    df.to_csv(out_folder / "parsed.csv", index=False)
    print(" Done. Results saved in:", out_folder)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python parser.py <input_pdf_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])













