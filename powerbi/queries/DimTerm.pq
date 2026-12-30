// DimTerm - 36 and 60 month loans.
let
    Source = StgLoans,
    Distinct = Table.Distinct(Table.SelectColumns(Source, {"TermMonths"})),
    Label = Table.AddColumn(Distinct, "TermLabel",
        each Text.From([TermMonths]) & " months", type text),
    Sorted = Table.Sort(Label, {{"TermMonths", Order.Ascending}}),
    Indexed = Table.AddIndexColumn(Sorted, "TermKey", 1, 1, Int64.Type),
    Final = Table.SelectColumns(Indexed, {"TermKey", "TermMonths", "TermLabel"})
in
    Final
