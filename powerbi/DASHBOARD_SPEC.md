# Power BI Dashboard Spec — Azure Food Order ETL

> **Honest note:** no `.pbix` file is included in this repository. This spec
> is the blueprint to build the report yourself (about 30–45 minutes in
> Power BI Desktop). Building it yourself means you can explain every visual
> in an interview instead of saying "it was already there".

## Data connection

- **Azure version:** Get Data → Azure SQL Database → server
  `<your-server>.database.windows.net`, database `food_order_dw`,
  Import mode. Load `fact_orders`, `dim_date`, `dim_customer`,
  `dim_restaurant`.
- **Local demo version:** Get Data → Text/CSV → `data/gold/*.csv` from the
  local pipeline run. Good enough to practise visuals without Azure.

## Model relationships

| From | To | Cardinality |
|---|---|---|
| `fact_orders[date_key]` | `dim_date[date_key]` | Many-to-one |
| `fact_orders[customer_id]` | `dim_customer[customer_id]` | Many-to-one |
| `fact_orders[restaurant_id]` | `dim_restaurant[restaurant_id]` | Many-to-one |

Mark `dim_date` as the date table (Table tools → Mark as date table →
`full_date`). Add the measures from `DAX_MEASURES.dax`.

## Page 1 — Executive Overview

- KPI cards: **Total Revenue**, **Delivered Orders**, **Avg Order Value**,
  **Cancellation Rate %**
- Line chart: Total Revenue by `dim_date[full_date]` (monthly)
- Bar chart: Total Revenue by `dim_restaurant[city]`
- Donut chart: Orders by `fact_orders[payment_method]`
- Slicers: month, city

## Page 2 — Restaurant Performance

- Table: restaurant name, city, cuisine, rating, Delivered Orders,
  Total Revenue, Avg Order Value (sorted by revenue, conditional formatting
  on revenue)
- Bar chart: Top 10 restaurants by Total Revenue (visual-level Top N filter)
- Scatter chart: rating (x) vs Total Revenue (y), one dot per restaurant
- Slicer: cuisine

## Page 3 — Operations & Customer Behaviour

- Column chart: orders by `fact_orders[order_hour]` (shows lunch/dinner peaks)
- Bar chart: Cancellation Rate % by city
- KPI cards: **Active Customers**, **Orders per Customer**,
  **Total Discount Given**, **Delivery Fee Collected**
- Matrix: month (rows) × status (columns) with order counts

## Formatting checklist

- Currency format `₹#,##0` on revenue measures, 1 decimal on percentages
- One accent colour, white background, page titles on every page
- Turn off "Summarization" on ID columns so Power BI does not sum them
