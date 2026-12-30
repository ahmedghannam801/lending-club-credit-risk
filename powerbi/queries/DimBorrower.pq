// DimBorrower - the application-time borrower profile: income band, DTI band,
// housing, employment band and income verification. ~2k combinations.
let
    Source = StgLoans,
    Distinct = Table.Distinct(Table.SelectColumns(Source,
        {"IncomeBand", "DtiBand", "home_ownership", "EmpBand", "verification_status"})),
    Sorted = Table.Sort(Distinct, {{"IncomeBand", Order.Ascending}, {"DtiBand", Order.Ascending},
        {"home_ownership", Order.Ascending}, {"EmpBand", Order.Ascending},
        {"verification_status", Order.Ascending}}),
    Indexed = Table.AddIndexColumn(Sorted, "BorrowerKey", 1, 1, Int64.Type),
    Renamed = Table.RenameColumns(Indexed, {{"home_ownership", "HomeOwnership"},
        {"verification_status", "VerificationStatus"}})
in
    Renamed
