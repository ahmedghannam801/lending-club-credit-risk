"""
03 - Build the DuckDB warehouse (star schema) from the cleaned loans.

Input  : data/clean/loans.parquet
DDL    : sql/01_schema.sql
Output : data/warehouse.duckdb   (dim_* + fact_loan + v_loans)
"""
import pathlib, time
import duckdb

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "lending_club.duckdb"


def main() -> None:
    if DB.exists():
        DB.unlink()
    con = duckdb.connect(str(DB), config={"memory_limit": "900MB", "threads": 1})
    con.execute("SET preserve_insertion_order=false")
    t0 = time.time()
    # the per-file row numbers restart every quarter, so the surrogate key is
    # assigned once here, over the whole book, in a deterministic order
    con.execute(f"""CREATE SCHEMA warehouse;
                    CREATE TABLE warehouse.loans AS
                    SELECT row_number() OVER (ORDER BY vintage_quarter, part_row) AS loan_key,
                           * EXCLUDE (part_row)
                    FROM read_parquet('{ROOT/'data'/'clean'/'loans.parquet'}')""")
    print(f"loaded {con.execute('SELECT count(*) FROM warehouse.loans').fetchone()[0]:,} loans "
          f"in {time.time()-t0:.1f}s")
    ddl = (ROOT / "sql" / "01_schema.sql").read_text()
    con.execute(ddl)
    for t in ["dim_date", "dim_grade", "dim_purpose", "dim_state", "dim_term", "dim_borrower", "fact_loan"]:
        n = con.execute(f"SELECT count(*) FROM warehouse.{t}").fetchone()[0]
        print(f"  {t:14s} {n:>9,} rows")
    lost = con.execute("""SELECT (SELECT count(*) FROM warehouse.loans)
                               - (SELECT count(*) FROM warehouse.fact_loan)""").fetchone()[0]
    print(f"rows lost in the dimension joins: {lost}")
    con.close()
    print(f"warehouse written to {DB} in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
