// DimState - borrower state plus US Census region.
let
    Source = StgLoans,
    Distinct = Table.Distinct(Table.SelectColumns(Source, {"addr_state"})),
    Region = Table.AddColumn(Distinct, "Region", each
        if List.Contains({"CT","ME","MA","NH","RI","VT","NJ","NY","PA"}, [addr_state]) then "Northeast"
        else if List.Contains({"IL","IN","MI","OH","WI","IA","KS","MN","MO","NE","ND","SD"}, [addr_state]) then "Midwest"
        else if List.Contains({"DE","FL","GA","MD","NC","SC","VA","DC","WV","AL","KY","MS","TN","AR","LA","OK","TX"}, [addr_state]) then "South"
        else if List.Contains({"AZ","CO","ID","MT","NV","NM","UT","WY","AK","CA","HI","OR","WA"}, [addr_state]) then "West"
        else "Other/territory", type text),
    Renamed = Table.RenameColumns(Region, {{"addr_state", "State"}}),
    Sorted = Table.Sort(Renamed, {{"State", Order.Ascending}}),
    Indexed = Table.AddIndexColumn(Sorted, "StateKey", 1, 1, Int64.Type),
    Final = Table.SelectColumns(Indexed, {"StateKey", "State", "Region"})
in
    Final
