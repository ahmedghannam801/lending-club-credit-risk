"""
01 - Download Lending Club public loan statistics files (resumable).

Source : https://resources.lendingclub.com/LoanStats_YYYYQn.csv.zip
Scope  : 2016Q1-2018Q4 (earlier quarters are no longer served from that path)
Output : data/raw/parts/<quarter>.parquet  then data/raw/raw_loans.parquet
Usage  : python src/01_download.py 2016Q1 2016Q2 ...     (writes parts)
         python src/01_download.py --combine              (concatenates parts)

Published-file quirks handled here: line 1 is a prospectus disclaimer and
line 2 is the real header; the trailing footer rows ("Total amount funded in
policy code ...") are dropped; `id` and `member_id` are blank in the public
release, so `loan_amnt` is the data-row marker.
"""
import io, json, pathlib, sys, urllib.request, zipfile
import pandas as pd

BASE = "https://resources.lendingclub.com/LoanStats_{q}.csv.zip"
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PARTS = RAW / "parts"
PARTS.mkdir(parents=True, exist_ok=True)


def fetch(quarter: str) -> None:
    out = PARTS / f"{quarter}.parquet"
    if out.exists():
        print(f"  {quarter}: cached")
        return
    blob = urllib.request.urlopen(BASE.format(q=quarter), timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        text = z.read(z.namelist()[0]).decode("utf-8", errors="replace")
    df = pd.read_csv(io.StringIO(text), skiprows=1, low_memory=False)
    df = df[df["loan_amnt"].notna()].copy()
    df["source_file"] = quarter
    df.to_parquet(out, index=False)
    print(f"  {quarter}: {len(df):,} loans -> {out.name}", flush=True)


def combine() -> None:
    parts = sorted(PARTS.glob("*.parquet"))
    df = pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)
    df.to_parquet(RAW / "raw_loans.parquet", index=False)
    profile = {
        "source": BASE.format(q="YYYYQn"),
        "quarters": [p.stem for p in parts],
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "loan_status_counts": {k: int(v) for k, v in df["loan_status"].value_counts().items()},
        "blank_columns": [c for c in df.columns if df[c].isna().all()],
        "null_share_pct": {c: round(float(df[c].isna().mean() * 100), 2) for c in df.columns},
    }
    (ROOT / "data" / "raw_profile.json").write_text(json.dumps(profile, indent=2))
    print(f"combined: {len(df):,} rows x {df.shape[1]} columns -> data/raw/raw_loans.parquet")
    print("blank columns:", profile["blank_columns"])
    print(df["loan_status"].value_counts().to_string())


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--combine"]:
        combine()
    else:
        for q in args:
            fetch(q)
