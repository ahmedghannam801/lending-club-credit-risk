// StgLoans  (staging query - the single place where cleaning happens)
// Every dimension and the fact table reference this query, so the cleaning and
// the derived bands are defined once and there are no circular references.
let
    Source = RawLoans,

    // ---- typing ---------------------------------------------------------
    Typed = Table.TransformColumnTypes(Source, {
        {"loan_amnt", type number}, {"funded_amnt", type number},
        {"installment", type number}, {"annual_inc", type number},
        {"dti", type number}, {"delinq_2yrs", type number},
        {"inq_last_6mths", type number}, {"open_acc", type number},
        {"pub_rec", type number}, {"revol_bal", type number},
        {"total_acc", type number}, {"mort_acc", type number},
        {"mths_since_last_delinq", type number},
        {"total_pymnt", type number}, {"total_rec_prncp", type number},
        {"total_rec_int", type number}, {"recoveries", type number},
        {"collection_recovery_fee", type number}, {"out_prncp", type number},
        {"last_pymnt_amnt", type number}}),

    // ---- text that should be numeric ------------------------------------
    // term arrives as " 36 months", int_rate as " 23.40%", revol_util as "45.6%"
    TermMonths = Table.AddColumn(Typed, "TermMonths",
        each try Number.From(Text.Select([term], {"0".."9"})) otherwise null, Int64.Type),
    IntRate = Table.AddColumn(TermMonths, "IntRatePct",
        each try Number.From(Text.Replace([int_rate], "%", "")) otherwise null, type number),
    // utilisation above 100% and DTI outside 0-100 are data-entry errors -> null
    RevolUtil = Table.AddColumn(IntRate, "RevolUtilPct", each
        let v = try Number.From(Text.Replace([revol_util], "%", "")) otherwise null
        in if v = null or v < 0 or v > 100 then null else v, type number),
    DtiClean = Table.AddColumn(RevolUtil, "Dti", each
        if [dti] = null or [dti] < 0 or [dti] > 100 then null else [dti], type number),

    // ---- employment length as years --------------------------------------
    EmpYears = Table.AddColumn(DtiClean, "EmpYears", each
        if [emp_length] = null or [emp_length] = "n/a" then null
        else if [emp_length] = "< 1 year" then 0.5
        else if [emp_length] = "10+ years" then 10
        else try Number.From(Text.Select([emp_length], {"0".."9"})) otherwise null, type number),

    // ---- dates ------------------------------------------------------------
    IssueDate = Table.AddColumn(EmpYears, "IssueDate", each
        try Date.From(DateTime.FromText("01-" & [issue_d], [Format = "dd-MMM-yyyy", Culture = "en-US"]))
        otherwise null, type date),
    CreditStart = Table.AddColumn(IssueDate, "EarliestCreditLine", each
        try Date.From(DateTime.FromText("01-" & [earliest_cr_line], [Format = "dd-MMM-yyyy", Culture = "en-US"]))
        otherwise null, type date),
    CreditMonths = Table.AddColumn(CreditStart, "CreditHistMonths", each
        if [EarliestCreditLine] = null or [IssueDate] = null then null
        else 12 * (Date.Year([IssueDate]) - Date.Year([EarliestCreditLine]))
             + (Date.Month([IssueDate]) - Date.Month([EarliestCreditLine])), Int64.Type),

    // ---- outcome flags -----------------------------------------------------
    StatusGroup = Table.AddColumn(CreditMonths, "StatusGroup", each
        if Text.StartsWith([loan_status], "Fully Paid") then "Fully Paid"
        else if Text.StartsWith([loan_status], "Charged Off") then "Charged Off"
        else if [loan_status] = "Default" then "Default"
        else "Open", type text),
    ResolvedFlag = Table.AddColumn(StatusGroup, "ResolvedFlag",
        each if [StatusGroup] = "Open" then 0 else 1, Int64.Type),
    DefaultFlag = Table.AddColumn(ResolvedFlag, "DefaultFlag",
        each if [StatusGroup] = "Charged Off" or [StatusGroup] = "Default" then 1 else 0, Int64.Type),

    // ---- bands used by the dimensions --------------------------------------
    IncomeBand = Table.AddColumn(DefaultFlag, "IncomeBand", each
        if [annual_inc] = null then "9. unknown"
        else if [annual_inc] < 25000 then "1. <25k"
        else if [annual_inc] < 50000 then "2. 25-50k"
        else if [annual_inc] < 75000 then "3. 50-75k"
        else if [annual_inc] < 100000 then "4. 75-100k"
        else if [annual_inc] < 150000 then "5. 100-150k"
        else "6. 150k+", type text),
    DtiBand = Table.AddColumn(IncomeBand, "DtiBand", each
        if [Dti] = null then "9. unknown"
        else if [Dti] < 10 then "1. <10"
        else if [Dti] < 20 then "2. 10-20"
        else if [Dti] < 30 then "3. 20-30"
        else if [Dti] < 40 then "4. 30-40"
        else "5. 40+", type text),
    EmpBand = Table.AddColumn(DtiBand, "EmpBand", each
        if [EmpYears] = null then "9. unknown"
        else if [EmpYears] < 1 then "1. <1y"
        else if [EmpYears] < 3 then "2. 1-3y"
        else if [EmpYears] < 6 then "3. 3-6y"
        else if [EmpYears] < 10 then "4. 6-10y"
        else "5. 10y+", type text),
    RateBand = Table.AddColumn(EmpBand, "RateBand", each
        if [IntRatePct] = null then "9. unknown"
        else if [IntRatePct] < 8 then "1. <8%"
        else if [IntRatePct] < 11 then "2. 8-11%"
        else if [IntRatePct] < 14 then "3. 11-14%"
        else if [IntRatePct] < 18 then "4. 14-18%"
        else if [IntRatePct] < 22 then "5. 18-22%"
        else "6. 22%+", type text),

    // ---- money ------------------------------------------------------------
    LoanToIncome = Table.AddColumn(RateBand, "LoanToIncomePct", each
        if [annual_inc] = null or [annual_inc] <= 0 then null
        else Number.Round([loan_amnt] / [annual_inc] * 100, 2), type number),
    NetReturn = Table.AddColumn(LoanToIncome, "NetReturn",
        each [total_pymnt] - [funded_amnt], type number),
    RecoveryRate = Table.AddColumn(NetReturn, "RecoveryRatePct", each
        if [DefaultFlag] = 1 and [funded_amnt] > 0
        then Number.Round([recoveries] / [funded_amnt] * 100, 2) else null, type number)
in
    RecoveryRate
