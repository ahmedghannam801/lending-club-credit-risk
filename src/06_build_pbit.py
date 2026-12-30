"""
06 - Build the Power BI template (.pbit) for the Lending Club project.

The queries read one gzipped CSV from the project's own site
(https://lending-club-credit-risk.surge.sh/downloads/fact_loan_2018q4.csv.gz),
which holds every loan issued in 2018 (495,242 rows, 25 columns). Power Query
decompresses the gzip in the query, so there are no local paths and refresh
works on any machine with internet access.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "_pbit"))
from pbit_builder import Model, page, visual, textbox, write

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA_URL = "https://lending-club-credit-risk.surge.sh/downloads/fact_loan_2018q4.csv.gz"

STG = [
    "let",
    f'    Url = "{DATA_URL}",',
    "    File = Binary.Decompress(Binary.Buffer(Web.Contents(Url)), Compression.GZip),",
    "    Csv = Csv.Document(File, [Delimiter = \",\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),",
    "    Promoted = Table.PromoteHeaders(Csv, [PromoteAllScalars = true]),",
    "    Typed = Table.TransformColumnTypes(Promoted, {",
    "        {\"date_key\", Int64.Type}, {\"loan_amnt\", type number}, {\"funded_amnt\", type number},",
    "        {\"int_rate_pct\", type number}, {\"annual_inc\", type number}, {\"dti\", type number},",
    "        {\"revol_util_pct\", type number}, {\"resolved_flag\", Int64.Type}, {\"default_flag\", Int64.Type},",
    "        {\"total_pymnt\", type number}, {\"total_rec_int\", type number}, {\"recoveries\", type number},",
    "        {\"out_prncp\", type number}, {\"net_return\", type number}}),",
    "    Key = Table.AddIndexColumn(Typed, \"LoanKey\", 1, 1, Int64.Type)",
    "in",
    "    Key",
]
FACT = ["let", "    Source = StgLoans,", "    Keep = Table.SelectColumns(Source,",
        "        {\"LoanKey\", \"date_key\", \"sub_grade\", \"purpose\", \"state\", \"term_label\",",
        "         \"income_band\", \"dti_band\", \"home_ownership\", \"emp_band\", \"verification_status\",",
        "         \"loan_amnt\", \"funded_amnt\", \"int_rate_pct\", \"annual_inc\", \"dti\", \"revol_util_pct\",",
        "         \"resolved_flag\", \"default_flag\", \"total_pymnt\", \"total_rec_int\", \"recoveries\",",
        "         \"out_prncp\", \"net_return\", \"rate_band\"})", "in", "    Keep"]
GRADE = ["let", "    Source = StgLoans,",
         "    Keep = Table.Distinct(Table.SelectColumns(Source, {\"grade\", \"sub_grade\"})),",
         "    Num = Table.AddColumn(Keep, \"GradeNum\", each Character.ToNumber([grade]) - Character.ToNumber(\"A\") + 1, Int64.Type),",
         "    Band = Table.AddColumn(Num, \"RiskBand\", each if [grade] = \"A\" or [grade] = \"B\" then \"Low risk\"",
         "        else if [grade] = \"C\" or [grade] = \"D\" then \"Medium risk\" else \"High risk\", type text)",
         "in", "    Band"]
PURPOSE = ["let", "    Source = StgLoans,",
           "    Keep = Table.Distinct(Table.SelectColumns(Source, {\"purpose\"})),",
           "    Group = Table.AddColumn(Keep, \"PurposeGroup\", each",
           "        if [purpose] = \"debt_consolidation\" then \"Debt consolidation\"",
           "        else if [purpose] = \"credit_card\" then \"Credit card\"",
           "        else if [purpose] = \"home_improvement\" or [purpose] = \"house\" then \"Home\"",
           "        else if [purpose] = \"small_business\" then \"Small business\"",
           "        else if List.Contains({\"car\",\"major_purchase\",\"medical\",\"moving\",\"vacation\",\"wedding\"}, [purpose])",
           "             then \"Big-ticket purchase\" else \"Other\", type text)",
           "in", "    Group"]
STATE = ["let", "    Source = StgLoans,",
         "    Keep = Table.Distinct(Table.SelectColumns(Source, {\"state\"})),",
         "    Region = Table.AddColumn(Keep, \"Region\", each",
         "        if List.Contains({\"CT\",\"ME\",\"MA\",\"NH\",\"RI\",\"VT\",\"NJ\",\"NY\",\"PA\"}, [state]) then \"Northeast\"",
         "        else if List.Contains({\"IL\",\"IN\",\"MI\",\"OH\",\"WI\",\"IA\",\"KS\",\"MN\",\"MO\",\"NE\",\"ND\",\"SD\"}, [state]) then \"Midwest\"",
         "        else if List.Contains({\"DE\",\"FL\",\"GA\",\"MD\",\"NC\",\"SC\",\"VA\",\"DC\",\"WV\",\"AL\",\"KY\",\"MS\",\"TN\",\"AR\",\"LA\",\"OK\",\"TX\"}, [state]) then \"South\"",
         "        else if List.Contains({\"AZ\",\"CO\",\"ID\",\"MT\",\"NV\",\"NM\",\"UT\",\"WY\",\"AK\",\"CA\",\"HI\",\"OR\",\"WA\"}, [state]) then \"West\"",
         "        else \"Other/territory\", type text)",
         "in", "    Region"]
BORROWER = ["let", "    Source = StgLoans,",
            "    Keep = Table.Distinct(Table.SelectColumns(Source,",
            "        {\"income_band\", \"dti_band\", \"home_ownership\", \"emp_band\", \"verification_status\"}))",
            "in", "    Keep"]
DATE = ["let", "    Source = StgLoans,",
        "    Keep = Table.Distinct(Table.SelectColumns(Source, {\"date_key\"})),",
        "    Year = Table.AddColumn(Keep, \"Year\", each Number.IntegerDivide([date_key], 10000), Int64.Type),",
        "    Month = Table.AddColumn(Year, \"MonthNum\", each Number.Mod(Number.IntegerDivide([date_key], 100), 100), Int64.Type)",
        "in", "    Month"]


def build(out_path):
    m = Model(name="LendingClubCreditRisk")
    stg = m.table("StgLoans", STG, hidden=True)
    for c, t in [("date_key", "int64"), ("grade", "string"), ("sub_grade", "string"), ("purpose", "string"),
                 ("state", "string"), ("term_label", "string"), ("income_band", "string"), ("dti_band", "string"),
                 ("home_ownership", "string"), ("emp_band", "string"), ("verification_status", "string"),
                 ("loan_amnt", "double"), ("funded_amnt", "double"), ("int_rate_pct", "double"),
                 ("annual_inc", "double"), ("dti", "double"), ("revol_util_pct", "double"),
                 ("resolved_flag", "int64"), ("default_flag", "int64"), ("total_pymnt", "double"),
                 ("total_rec_int", "double"), ("recoveries", "double"), ("out_prncp", "double"),
                 ("net_return", "double"), ("rate_band", "string"), ("LoanKey", "int64")]:
        stg.column(c, t)

    fact = m.table("FactLoan", FACT)
    for c, t, s in [("LoanKey", "int64", "none"), ("date_key", "int64", "none"), ("sub_grade", "string", "none"),
                    ("purpose", "string", "none"), ("state", "string", "none"), ("term_label", "string", "none"),
                    ("income_band", "string", "none"), ("dti_band", "string", "none"),
                    ("home_ownership", "string", "none"), ("emp_band", "string", "none"),
                    ("verification_status", "string", "none"), ("loan_amnt", "double", "sum"),
                    ("funded_amnt", "double", "sum"), ("int_rate_pct", "double", "none"),
                    ("annual_inc", "double", "none"), ("dti", "double", "none"),
                    ("revol_util_pct", "double", "none"), ("resolved_flag", "int64", "none"),
                    ("default_flag", "int64", "none"), ("total_pymnt", "double", "sum"),
                    ("total_rec_int", "double", "sum"), ("recoveries", "double", "sum"),
                    ("out_prncp", "double", "sum"), ("net_return", "double", "sum"),
                    ("rate_band", "string", "none")]:
        fact.column(c, t, hidden=c not in ("loan_amnt", "funded_amnt", "int_rate_pct", "default_flag"),
                    summarize=s)

    grade = m.table("DimGrade", GRADE)
    grade.column("grade", "string").column("sub_grade", "string").column("GradeNum", "int64").column("RiskBand", "string")
    purpose = m.table("DimPurpose", PURPOSE)
    purpose.column("purpose", "string").column("PurposeGroup", "string")
    state = m.table("DimState", STATE)
    state.column("state", "string").column("Region", "string")
    borrower = m.table("DimBorrower", BORROWER)
    for c in ["income_band", "dti_band", "home_ownership", "emp_band", "verification_status"]:
        borrower.column(c, "string")
    date = m.table("DimDate", DATE)
    date.column("date_key", "int64").column("Year", "int64").column("MonthNum", "int64")

    ms = m.table("_Measures")
    ms.column("Dummy", "string", hidden=True)
    ms.measure("Loans", "COUNTROWS ( FactLoan )", "#,0", "01 Volume")
    ms.measure("Funded Amount", "SUM ( FactLoan[funded_amnt] )", "$#,0", "01 Volume")
    ms.measure("Average Loan Size", "DIVIDE ( [Funded Amount], [Loans] )", "$#,0", "01 Volume")
    ms.measure("Average Interest Rate", "DIVIDE ( SUMX ( FactLoan, FactLoan[funded_amnt] * FactLoan[int_rate_pct] ), [Funded Amount] )", "0.00%", "01 Volume")
    ms.measure("Resolved Loans", "CALCULATE ( [Loans], FactLoan[resolved_flag] = 1 )", "#,0", "02 Credit")
    ms.measure("Resolved Share", "DIVIDE ( [Resolved Loans], [Loans] )", "0.0%", "02 Credit")
    ms.measure("Defaults", "CALCULATE ( [Loans], FactLoan[default_flag] = 1 )", "#,0", "02 Credit")
    ms.measure("Default Rate", "DIVIDE ( [Defaults], [Resolved Loans] )", "0.00%", "02 Credit")
    ms.measure("Charged Off Amount", "CALCULATE ( [Funded Amount], FactLoan[default_flag] = 1 )", "$#,0", "02 Credit")
    ms.measure("Recoveries", "SUM ( FactLoan[recoveries] )", "$#,0", "02 Credit")
    ms.measure("Recovery Rate", "DIVIDE ( [Recoveries], [Charged Off Amount] )", "0.00%", "02 Credit")
    ms.measure("Loss Given Default", "1 - [Recovery Rate]", "0.0%", "02 Credit")
    ms.measure("Expected Loss %", "[Default Rate] * [Loss Given Default]", "0.0%", "02 Credit")
    ms.measure("Interest Collected", "SUM ( FactLoan[total_rec_int] )", "$#,0", "03 Profitability")
    ms.measure("Net Return", "SUM ( FactLoan[net_return] )", "$#,0", "03 Profitability")
    ms.measure("Net Return %", "DIVIDE ( [Net Return], [Funded Amount] )", "0.00%", "03 Profitability")
    ms.measure("High Risk Funded", "CALCULATE ( [Funded Amount], DimGrade[RiskBand] = \"High risk\" )", "$#,0", "04 Risk mix")
    ms.measure("High Risk Share", "DIVIDE ( [High Risk Funded], [Funded Amount] )", "0.0%", "04 Risk mix")
    ms.measure("Default Rate vs Portfolio", "[Default Rate] - CALCULATE ( [Default Rate], ALL ( DimGrade ) )", "0.00%", "04 Risk mix")
    ms.measure("Purpose Risk Rank", "RANKX ( ALL ( DimPurpose[PurposeGroup] ), [Default Rate], , DESC )", "#,0", "04 Risk mix")
    ms.measure("KPI Default Rate", "FORMAT ( [Default Rate], \"0.0%\" )", None, "05 Presentation")

    m.relationship("FactLoan", "sub_grade", "DimGrade", "sub_grade")
    m.relationship("FactLoan", "purpose", "DimPurpose", "purpose")
    m.relationship("FactLoan", "state", "DimState", "state")
    m.relationship("FactLoan", "date_key", "DimDate", "date_key")

    p1 = page("Portfolio overview", [
        textbox("t1", 20, 16, 900, 50, "Lending Club credit risk, 2018 vintage", size="20pt", bold=True),
        textbox("t2", 20, 66, 900, 30,
                "Source: Lending Club public loan statistics, LoanStats_2018Q1-Q4 (resources.lendingclub.com).",
                size="9pt", color="#6B7280"),
        visual("card", "v1", 20, 110, 240, 110, "_Measures", values=[("Loans", True, None)], title="Loans"),
        visual("card", "v2", 275, 110, 240, 110, "_Measures", values=[("Funded Amount", True, None)], title="Funded"),
        visual("card", "v3", 530, 110, 240, 110, "_Measures", values=[("Default Rate", True, None)], title="Default rate"),
        visual("card", "v4", 785, 110, 240, 110, "_Measures", values=[("Net Return %", True, None)], title="Net return"),
        visual("clusteredColumnChart", "v5", 20, 240, 620, 220, "DimGrade",
               category=[("grade", False, None)], values=[("Default Rate", True, None)], title="Default rate by grade"),
        visual("clusteredColumnChart", "v6", 650, 240, 610, 220, "DimGrade",
               category=[("grade", False, None)], values=[("Net Return %", True, None)], title="Net return by grade"),
        visual("clusteredColumnChart", "v7", 20, 470, 620, 220, "DimPurpose",
               category=[("PurposeGroup", False, None)], values=[("Default Rate", True, None)], title="Default rate by purpose"),
        visual("clusteredColumnChart", "v8", 650, 470, 610, 220, "DimBorrower",
               category=[("dti_band", False, None)], values=[("Default Rate", True, None)], title="Default rate by DTI band"),
    ])
    p2 = page("Risk detail", [
        textbox("t3", 20, 16, 900, 50, "Where the loss comes from", size="20pt", bold=True),
        visual("clusteredColumnChart", "v9", 20, 90, 620, 280, "DimState",
               category=[("state", False, None)], values=[("Default Rate", True, None)], title="Default rate by state"),
        visual("clusteredColumnChart", "v10", 650, 90, 610, 280, "DimBorrower",
               category=[("income_band", False, None)], values=[("Default Rate", True, None)], title="Default rate by income band"),
        visual("clusteredColumnChart", "v11", 20, 390, 620, 280, "DimGrade",
               category=[("RiskBand", False, None)], values=[("Funded Amount", True, None)], title="Funded by risk band"),
        visual("tableEx", "v12", 650, 390, 610, 280, "DimGrade",
               category=[("sub_grade", False, None)],
               values=[("Loans", True, None), ("Default Rate", True, None), ("Net Return %", True, None)],
               title="Sub-grade detail"),
    ])
    return write(out_path, m, [p1, p2],
                 description="Lending Club 2018 vintage credit risk. Refresh reads the gzipped CSV hosted with this project.")


if __name__ == "__main__":
    p = build(ROOT / "powerbi" / "lending-club-credit-risk.pbit")
    print("written", p, p.stat().st_size, "bytes")
