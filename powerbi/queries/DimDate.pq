// DimDate - one row per origination month, marked as the model's date table.
let
    Source = StgLoans,
    Months = Table.Distinct(Table.SelectColumns(Source, {"IssueDate"})),
    WithKey = Table.AddColumn(Months, "DateKey",
        each Date.Year([IssueDate]) * 100 + Date.Month([IssueDate]), Int64.Type),
    Attributes = Table.AddColumn(WithKey, "Year", each Date.Year([IssueDate]), Int64.Type),
    Quarter = Table.AddColumn(Attributes, "Quarter", each Date.QuarterOfYear([IssueDate]), Int64.Type),
    YearQuarter = Table.AddColumn(Quarter, "YearQuarter",
        each Text.From([Year]) & "-Q" & Text.From([Quarter]), type text),
    MonthNum = Table.AddColumn(YearQuarter, "MonthNum", each Date.Month([IssueDate]), Int64.Type),
    MonthName = Table.AddColumn(MonthNum, "MonthName", each Date.ToText([IssueDate], "MMM", "en-US"), type text),
    YearMonth = Table.AddColumn(MonthName, "YearMonth",
        each Text.From([Year]) & "-" & Text.PadStart(Text.From([MonthNum]), 2, "0"), type text),
    Renamed = Table.RenameColumns(YearMonth, {{"IssueDate", "Date"}}),
    Final = Table.SelectColumns(Renamed,
        {"DateKey", "Date", "Year", "Quarter", "YearQuarter", "MonthNum", "MonthName", "YearMonth"}),
    Sorted = Table.Sort(Final, {{"Date", Order.Ascending}})
in
    Sorted
