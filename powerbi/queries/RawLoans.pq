// RawLoans
// Reads every quarterly LoanStats CSV in one folder and stacks them.
// The published files are messy in a specific way: line 1 is a prospectus
// disclaimer, line 2 is the real header, and the last two lines are footer
// totals. Csv.Document is told to skip the first line, the header is promoted,
// and rows without a loan amount are dropped (that removes the footer).
let
    Source = Folder.Files("C:\lending-club\data\raw\csv"),
    CsvFiles = Table.SelectRows(Source, each [Extension] = ".csv"),
    Parsed = Table.AddColumn(CsvFiles, "Data", each
        let
            raw = Csv.Document([Content],
                    [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
            withoutDisclaimer = Table.Skip(raw, 1),
            promoted = Table.PromoteHeaders(withoutDisclaimer, [PromoteAllScalars = true]),
            onlyLoanRows = Table.SelectRows(promoted,
                    each [loan_amnt] <> null and [loan_amnt] <> ""),
            withVintage = Table.AddColumn(onlyLoanRows, "VintageQuarter",
                    each Text.BetweenDelimiters([Source.Name], "LoanStats_", ".csv"))
        in
            withVintage),
    Combined = Table.Combine(Parsed[Data]),
    RemovedEmpty = Table.SelectColumns(Combined,
        {"loan_amnt", "funded_amnt", "term", "int_rate", "installment", "grade", "sub_grade",
         "emp_length", "home_ownership", "annual_inc", "verification_status", "issue_d",
         "loan_status", "purpose", "addr_state", "dti", "delinq_2yrs", "earliest_cr_line",
         "inq_last_6mths", "open_acc", "pub_rec", "revol_bal", "revol_util", "total_acc",
         "mort_acc", "mths_since_last_delinq", "application_type", "initial_list_status",
         "total_pymnt", "total_rec_prncp", "total_rec_int", "recoveries",
         "collection_recovery_fee", "out_prncp", "last_pymnt_d", "last_pymnt_amnt",
         "debt_settlement_flag", "VintageQuarter"})
in
    RemovedEmpty
