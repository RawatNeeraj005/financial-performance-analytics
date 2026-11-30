# TMDL snippets

Illustrative TMDL (Tabular Model Definition Language) for the semantic model's key objects:
the date table, the sales fact with a few measures, the assumption/what-if tables, relationships and
the data-folder parameter. They are written to the TMDL schema used by Power BI Desktop projects
(PBIP) but were **not** round-tripped through Power BI Desktop in this repo. To use them, create a PBIP
project, import the gold CSVs, and compare/merge these definitions in the `definition/` folder.

| File | Contents |
|---|---|
| `expressions.tmdl` | `DataFolder` parameter (path to `data/output/gold/`) |
| `relationships.tmdl` | All model relationships (single direction, many-to-one) |
| `tables/Date.tmdl` | Date table, sort-by columns, `DateWithSales` calculated column |
| `tables/Sales.tmdl` | Sales fact columns + core P&L measures |
| `tables/Assumptions.tmdl` | Opex what-if parameters and restocking flag |

Full measure list: [../measures.dax](../measures.dax).
