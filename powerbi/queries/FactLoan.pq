// FactLoan - one row per funded loan, keys and numbers only.
// The attribute columns live in the dimensions; the fact keeps the keys plus
// the measures, so the model is a proper star and the file stays small.
let
    Source = StgLoans,
    WithLoanKey = Table.AddIndexColumn(Source, "LoanKey", 1, 1, Int64.Type),

    // foreign keys
    WithDate = Table.NestedJoin(WithLoanKey, {"IssueDate"}, DimDate, {"Date"}, "d", JoinKind.LeftOuter),
    DateKey = Table.ExpandTableColumn(WithDate, "d", {"DateKey"}, {"DateKey"}),
    WithGrade = Table.NestedJoin(DateKey, {"grade", "sub_grade"}, DimGrade, {"grade", "sub_grade"}, "g", JoinKind.LeftOuter),
    GradeKey = Table.ExpandTableColumn(WithGrade, "g", {"GradeKey"}, {"GradeKey"}),
    WithPurpose = Table.NestedJoin(GradeKey, {"purpose"}, DimPurpose, {"purpose"}, "p", JoinKind.LeftOuter),
    PurposeKey = Table.ExpandTableColumn(WithPurpose, "p", {"PurposeKey"}, {"PurposeKey"}),
    WithState = Table.NestedJoin(PurposeKey, {"addr_state"}, DimState, {"State"}, "s", JoinKind.LeftOuter),
    StateKey = Table.ExpandTableColumn(WithState, "s", {"StateKey"}, {"StateKey"}),
    WithTerm = Table.NestedJoin(StateKey, {"TermMonths"}, DimTerm, {"TermMonths"}, "t", JoinKind.LeftOuter),
    TermKey = Table.ExpandTableColumn(WithTerm, "t", {"TermKey"}, {"TermKey"}),
    WithBorrower = Table.NestedJoin(TermKey,
        {"IncomeBand", "DtiBand", "home_ownership", "EmpBand", "verification_status"},
        DimBorrower, {"IncomeBand", "DtiBand", "HomeOwnership", "EmpBand", "VerificationStatus"},
        "b", JoinKind.LeftOuter),
    BorrowerKey = Table.ExpandTableColumn(WithBorrower, "b", {"BorrowerKey"}, {"BorrowerKey"}),

    // numbers and flags only
    Fact = Table.SelectColumns(BorrowerKey,
        {"LoanKey", "DateKey", "GradeKey", "PurposeKey", "StateKey", "TermKey", "BorrowerKey",
         "loan_amnt", "funded_amnt", "installment", "IntRatePct", "RateBand",
         "annual_inc", "Dti", "RevolUtilPct", "delinq_2yrs", "inq_last_6mths",
         "open_acc", "pub_rec", "CreditHistMonths", "LoanToIncomePct",
         "StatusGroup", "ResolvedFlag", "DefaultFlag",
         "total_pymnt", "total_rec_prncp", "total_rec_int", "recoveries", "out_prncp",
         "NetReturn", "RecoveryRatePct"}),
    Renamed = Table.RenameColumns(Fact, {{"Dti", "DtiPct"}})
in
    Renamed
