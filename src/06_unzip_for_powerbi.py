"""
06 - Prepare the raw CSVs for Power Query.

Power Query's Binary.Decompress only handles GZip, so the Lending Club zips are
unpacked here once; powerbi/queries/*.pq then read the CSV folder directly.

Input  : data/raw/zips/LoanStats_YYYYQn.csv.zip
Output : data/raw/csv/LoanStats_YYYYQn.csv
"""
import pathlib, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw" / "zips"
DST = ROOT / "data" / "raw" / "csv"
DST.mkdir(parents=True, exist_ok=True)
for z in sorted(SRC.glob("*.zip")):
    with zipfile.ZipFile(z) as zf:
        for name in zf.namelist():
            target = DST / name
            if not target.exists():
                with zf.open(name) as src, open(target, "wb") as out:
                    out.write(src.read())
                print("unpacked", name)
print(f"{len(list(DST.glob('*.csv')))} CSV files in {DST}")
