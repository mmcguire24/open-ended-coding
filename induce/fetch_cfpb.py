"""Fetch the CFPB student-loan complaint narratives used by H9 (docs/plan_question_graph.md section 12).

Source: CFPB Consumer Complaint Database Narratives Archive (FOIA reading room), export 8,
complaints received November-December 2024. Public data; the CFPB redacts personal details as XXXX.

Writes two files under data/raw/cfpb_sl/ (gitignored), kept apart on purpose:
  narratives.csv  complaint_id, date_received, text      <- the only file the builder reads
  reference.csv   complaint_id, sub_product, issue, sub_issue, company   <- the consumer's own form choices;
                  never shown to any model step, for later scoring only
Only complaints with product "Student loan" and a non-empty narrative are kept.
Usage: python3 -m induce.fetch_cfpb
"""
import csv, io, os, subprocess, zipfile

URL = "https://files.consumerfinance.gov/f/documents/CCDB_Export_8_November_2024_through_December_2024.zip"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "cfpb_sl")
PRODUCT = "Student loan"


def main():
    os.makedirs(OUT, exist_ok=True)
    zp = os.path.join(OUT, os.path.basename(URL))
    if not os.path.exists(zp):
        subprocess.run(["curl", "-sfL", "--max-time", "600", "-o", zp, URL], check=True)
    csv.field_size_limit(10 ** 9)
    z = zipfile.ZipFile(zp)
    f = io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="replace", newline="")
    n = 0
    with open(os.path.join(OUT, "narratives.csv"), "w", newline="") as a, \
         open(os.path.join(OUT, "reference.csv"), "w", newline="") as b:
        wa, wb = csv.writer(a), csv.writer(b)
        wa.writerow(["complaint_id", "date_received", "text"])
        wb.writerow(["complaint_id", "sub_product", "issue", "sub_issue", "company"])
        for row in csv.DictReader(f):
            t = " ".join((row["Consumer complaint narrative"] or "").split())
            if row["Product"] != PRODUCT or not t:
                continue
            wa.writerow([row["Complaint ID"], row["Date received"], t])
            wb.writerow([row["Complaint ID"], row["Sub-product"], row["Issue"], row["Sub-issue"], row["Company"]])
            n += 1
    os.remove(zp)
    print(f"{n} {PRODUCT} narratives -> {OUT}")


if __name__ == "__main__":
    main()
