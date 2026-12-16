# Manufacturing ERP & Material Requirements Planning Simulator

A Python, SQLite and Streamlit portfolio project simulating a fictional electronics manufacturer's material planning process. The model covers a 12-week horizon (January–March 2027), two finished goods, three subassemblies, eight purchased materials, four suppliers and 18 direct BOM relationships.
## Interactive ERP Dashboard

### Baseline Planning Overview

![Dashboard](Dashboard.png)

### Supplier Purchase Exposure and Planning Exceptions

![Supplier Analysis](Supplier-Analysis.png)

### Demand Increase Scenario (+20%)

![Demand Increase](Demand-Increase.png)

### Combined Demand and Supplier Disruption Scenario

![Supplier Disruption](Supplier-Disruption.png)

### Material Requirements Planning

![MRP Analysis](MRP-Analysis.png)

### SQLite Scenario Audit

![SQL Audit](SQL-Audit.png)
## Business objective

Translate finished-goods demand into time-phased manufacturing and procurement suggestions, account for inventory and existing supply, flag timing exceptions, and quantify how demand and supplier disruptions change the plan. This is an original educational simulator, not an SAP/APplus integration or a production ERP implementation.

## Features

- Multi-level BOM explosion, including shared components
- Weekly inventory netting, safety-stock targets and fixed-lot rounding
- Planned manufacturing and purchasing receipts and offset release dates
- Demand adjustment and supplier delay scenarios
- Procurement value and supplier-level exposure
- Material-level planning tables, exception reports and CSV downloads
- SQLite master data, explicit scenario audit and sample analytical SQL
- Automated unit tests

## Run locally (Windows PowerShell)

Open PowerShell inside the extracted project directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe database.py
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://127.0.0.1:8501 if the browser does not open automatically. This address works only while your local Streamlit server is running. Stop it with Ctrl+C. The database is generated locally and preserved on subsequent runs.

## Model design

SQLite stores item master data, suppliers, direct BOM relationships, independent demand, scheduled receipts and saved scenario runs/order lines. Python sorts the BOM in parent-before-child order, rejects cycles and processes each item by week.

1. Gross requirements = independent demand + dependent demand from planned parent releases.
2. Balance before planned receipts = opening stock + scheduled receipts − gross requirements.
3. Net requirement = max(0, safety stock − balance before planned receipts).
4. Planned receipt = net requirement rounded up to a multiple of the fixed lot size.
5. Planned release week = receipt week − lead time.
6. Projected ending stock = balance before planned receipts + planned receipt.

Pre-horizon release dates are flagged as expedition exceptions; the first available week is used to explode their component requirements. Shared components combine requirements from all parent releases before their own netting.

## Example scenarios

| KPI | Baseline | Demand +20% | Demand +20%, Aurora supplier delay +2 weeks |
|---|---:|---:|---:|
| Finished-goods demand (units) | 2,950 | 3,540 | 3,540 |
| Planned purchase value | €97,265 | €126,190 | €126,190 |
| Purchase order suggestions | 65 | 73 | 74 |
| Production order suggestions | 57 | 57 | 57 |
| Expedite exceptions | 10 | 15 | 22 |

The combined scenario increases timing exceptions without changing total planned procurement value relative to the demand-only scenario. This illustrates the difference between material quantity/cost and timing risk in this dataset.

## SQL audit

Use the SQL audit tab to save a scenario explicitly. Saved orders and their scenario parameters are written within one SQLite transaction. Review the audit summary or run the read-only examples in `queries.sql` using a local SQLite client. The number of saved runs is local history, not a model KPI.

## Limitations

All data are fictional. The plan is unconstrained: projected balances assume planned receipts arrive by the required date, even if lead times imply an infeasible pre-horizon release. Expedition flags indicate timing risk rather than resolved shortages. Existing scheduled assembly receipts are treated as committed, with no additional component explosion. Demand is deterministic within a scenario; there is no capacity scheduling, actual order execution, alternate sourcing, or operational validation. Purchase value covers only suggested new purchase quantities at fixed prices; it excludes existing commitments, manufacturing labor, freight and overhead.

## Repository contents

- `database.py`: SQLite schema, deterministic master data and scenario audit
- `mrp.py`: Time-phased MRP calculation engine
- `app.py`: Interactive Streamlit dashboard
- `test_mrp.py`: Seven automated tests
- `queries.sql`: SQL analysis examples
- `requirements.txt`: Python dependencies
- `.streamlit/config.toml`: Dashboard theme and local server configuration
