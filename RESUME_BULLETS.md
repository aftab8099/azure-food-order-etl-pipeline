# Resume Bullets — Azure Food Order ETL Pipeline

Pick 3–4. Every number below comes from the verified local run in the
README — nothing is inflated, and the data is synthetic (say so if asked).

**Project title line:**
Azure Food Order ETL Pipeline | ADLS Gen2, Azure Data Factory, Azure SQL, Power BI, Python

**Bullets:**

- Built an end-to-end ETL pipeline for food-order data using a medallion
  architecture (bronze/silver/gold) on ADLS Gen2, orchestrated with Azure
  Data Factory (Copy activities, Mapping Data Flow, daily schedule trigger).
- Implemented data-quality checks (duplicate detection, missing keys,
  invalid status/date, amount reconciliation) that quarantined 65 of 5,025
  synthetic order rows with per-row rejection reasons instead of silently
  dropping them.
- Modelled an Azure SQL star schema (fact_orders + date/customer/restaurant
  dimensions) with an idempotent stored-procedure load, so pipeline re-runs
  never create duplicates.
- Wrote infrastructure as code (Bicep) for the storage account, Data
  Factory, Azure SQL and Key Vault with cost-conscious SKUs; secrets are
  read from Key Vault via managed identity, never hard-coded.
- Built a locally runnable Python simulation of the full pipeline with a
  15-test pytest suite covering transformation, quarantine and load logic,
  so the project is verifiable without an Azure subscription.
- Designed a 3-page Power BI dashboard (executive overview, restaurant
  performance, operations) with DAX measures for revenue, average order
  value and cancellation rate.

**Skills line:**
Azure Data Factory · ADLS Gen2 · Azure SQL Database · Power BI (DAX) ·
Python · SQL · Bicep (IaC) · Medallion Architecture · Data Quality ·
Star Schema Modelling
