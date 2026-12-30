// DimGrade - the 35 Lending Club sub-grades, with a sortable numeric order.
let
    Source = StgLoans,
    Distinct = Table.Distinct(Table.SelectColumns(Source, {"grade", "sub_grade"})),
    GradeNum = Table.AddColumn(Distinct, "GradeNum",
        each Character.ToNumber([grade]) - Character.ToNumber("A") + 1, Int64.Type),
    RiskBand = Table.AddColumn(GradeNum, "RiskBand", each
        if [grade] = "A" or [grade] = "B" then "Low risk"
        else if [grade] = "C" or [grade] = "D" then "Medium risk"
        else "High risk", type text),
    Sorted = Table.Sort(RiskBand, {{"sub_grade", Order.Ascending}}),
    Indexed = Table.AddIndexColumn(Sorted, "GradeKey", 1, 1, Int64.Type),
    Final = Table.SelectColumns(Indexed, {"GradeKey", "grade", "sub_grade", "GradeNum", "RiskBand"})
in
    Final
