// DimPurpose - loan purpose plus the reporting group used on page 2.
let
    Source = StgLoans,
    Distinct = Table.Distinct(Table.SelectColumns(Source, {"purpose"})),
    Group = Table.AddColumn(Distinct, "PurposeGroup", each
        if [purpose] = "debt_consolidation" then "Debt consolidation"
        else if [purpose] = "credit_card" then "Credit card"
        else if [purpose] = "home_improvement" or [purpose] = "house" then "Home"
        else if [purpose] = "small_business" then "Small business"
        else if List.Contains({"car", "major_purchase", "medical", "moving", "vacation", "wedding"}, [purpose])
             then "Big-ticket purchase"
        else "Other", type text),
    Sorted = Table.Sort(Group, {{"purpose", Order.Ascending}}),
    Indexed = Table.AddIndexColumn(Sorted, "PurposeKey", 1, 1, Int64.Type),
    Final = Table.SelectColumns(Indexed, {"PurposeKey", "purpose", "PurposeGroup"})
in
    Final
