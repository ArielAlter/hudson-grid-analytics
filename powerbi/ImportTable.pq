// Power Query function. Supply the local powerbi folder and a CSV filename stem.
(folder as text, tableName as text) as table =>
let
    rows = Csv.Document(File.Contents(folder & "/" & tableName & ".csv"), [Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv]),
    headers = Table.PromoteHeaders(rows, [PromoteAllScalars=true]),
    types = List.Transform(Table.ColumnNames(headers), (c) => {c,
        if List.Contains({"fips","county","model","action","event_type"},c) then type text
        else if c="date" then type date
        else if List.Contains({"samples","peak","event_id"},c) then Int64.Type
        else type number}),
    typed = Table.TransformColumnTypes(headers,types,"en-US")
in
    typed
