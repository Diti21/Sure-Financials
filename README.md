

# Credit Card Statement Parser

A Python-based project that automatically extracts key financial data from real-world credit card statements of five major issuers. The parser handles diverse PDF layouts and outputs structured JSON and CSV summaries.

## Objective

To build a PDF parser that extracts essential financial details from credit card statements across five major credit card providers, simulating a real-world financial data processing use case.

## Key Features

* Supports 5 different issuers: American Express, CitiBank, Chase (CFPB sample), U.S. Bank, and ICICI Bank.
* Extracts 5 key data points from each statement:

  1. Card Issuer
  2. Card Last 4 Digits
  3. Billing Period
  4. Payment Due Date
  5. New Balance
* Handles both machine-readable PDFs and scanned statements using pytesseract OCR.
* Uses a combination of pdfplumber, PyMuPDF, and regex-based text extraction.
* Outputs both individual JSON files and a combined CSV of parsed data.

## Tech Stack

* Language: Python
* Libraries: pdfplumber, PyMuPDF, pytesseract, pandas, fuzzywuzzy, python-dotenv, Pillow, dateutil

## Project Structure

credit-card-parser/
│
├── parser.py                                # Main parser code
├── requirements.txt                         # Dependencies
├── .gitignore                               # Ignore venv and temp files
├── samples/                                 # Sample credit card statements
│   ├── americanexpress.pdf
│   ├── cfpb.pdf
│   ├── citi.pdf
│   ├── us_bank.pdf
│   ├── chase.pdf
│   └── icici_sample_statement.pdf
├── results/                                 # JSON + CSV outputs
│   ├── americanexpress.json
│   ├── citi.json
│   ├── parsed.csv
│   └── ...
├── Credit_Card_Statement_Parser_Final_Report.docx  # Full project report
└── README.md

## How to Run

1. Install dependencies
   pip install -r requirements.txt

2. Run the parser
   python parser.py samples/ results/

3. View results

   * Individual JSONs → in results/
   * Combined summary → results/parsed.csv

## Sample Extracted Output

{
"file": "us_bank.pdf",
"issuer": "U.S. Bank",
"card_last4": "8897",
"payment_due_date": "2025-02-11",
"new_balance": "$1,200.00",
"billing_period": "2024-12-17 - 2025-01-15"
}

## About the Data

* Four of the five PDFs (Amex, Citi, CFPB/Chase, and U.S. Bank) are authentic bank or educational samples publicly available online.
* The ICICI Bank statement was simulated to match real ICICI formats for including an Indian issuer.
* No personal or sensitive data was used in this project.

## Challenges Faced

* Handling layout inconsistencies across different banks.
* Extracting text from scanned (image-based) PDFs.
* Parsing non-standard date and currency formats.

## Possible Future Improvements

* Add AI/NLP-based field detection for better accuracy.
* Include transaction-level parsing and visualization dashboard.
* Extend support for Indian banks like HDFC, SBI, and Axis.

## Author

Diti Mehta
NMIMS University
Credit Card Statement Parser – Internship Project 
Submitted on: 2nd November 2025

## License

This project is for educational and demonstrative purposes only.
All sample statements used are publicly available and non-confidential.

