# Architecture — Azure Food Order ETL Pipeline

## Diagram

```mermaid
flowchart LR
    subgraph Source
        CSV[Food order CSV files<br/>orders / customers / restaurants]
    end

    subgraph ADLS["ADLS Gen2 (medallion containers)"]
        LAND[landing]
        BRONZE[bronze<br/>raw, untouched]
        SILVER[silver<br/>cleaned]
        GOLD[gold<br/>aggregates]
        QUAR[quarantine<br/>bad rows + reason]
    end

    subgraph ADF["Azure Data Factory"]
        COPY1[Copy activity<br/>ingest]
        FLOW[Mapping Data Flow<br/>clean + DQ checks]
        COPY2[Copy activity<br/>to SQL staging]
        SP[Stored procedure activity<br/>load star schema]
        TRIG[Daily trigger 02:00 IST]
    end

    subgraph SQL["Azure SQL Database"]
        STG[stg_orders]
        FACT[fact_orders]
        DIMS[dim_date / dim_customer<br/>dim_restaurant]
    end

    KV[Key Vault<br/>SQL connection secret]
    PBI[Power BI<br/>3-page dashboard]

    CSV --> LAND --> COPY1 --> BRONZE --> FLOW
    FLOW --> SILVER
    FLOW --> QUAR
    SILVER --> COPY2 --> STG --> SP --> FACT
    SP --> DIMS
    SILVER --> GOLD
    FACT --> PBI
    DIMS --> PBI
    GOLD --> PBI
    KV -. secret at runtime .-> ADF
    TRIG -. schedule .-> ADF
```

## Local simulation mapping

The same flow runs on a laptop with no Azure subscription:

| Azure service | Local stand-in |
|---|---|
| ADLS Gen2 containers | `data/bronze`, `data/silver`, `data/gold`, `data/quarantine` folders |
| ADF Copy + Data Flow | `src/generate_data.py` + `src/transform.py` |
| Azure SQL Database | SQLite file `data/warehouse.db` (identical star schema) |
| ADF trigger | Run `python -m src.run_pipeline` manually (or cron / Task Scheduler) |
| Power BI | Gold CSVs + `data/gold/analytics_summary.json` |

## Interview explanation guide (simple English)

Use these lines as a starting point — samjho, ratta mat maro. Interviewer
ko flow samajh aana chahiye, exact words nahi.

**One-line summary:**
> "I built an end-to-end ETL pipeline for food-order data on Azure. Raw CSV
> files land in ADLS Gen2, Azure Data Factory cleans them with data-quality
> checks, bad rows go to a quarantine folder, clean data loads into an Azure
> SQL star schema, and Power BI reports on top of it."

**Layer by layer:**

1. **Bronze (raw layer)** — "Bronze me data bilkul raw rakha hai, koi change
   nahi. Agar kal ko logic galat nikle, to bronze se dobara process kar
   sakte hain. Ye mera safety backup hai."
2. **Silver (clean layer)** — "Silver me cleaned data hai. Yahan duplicate
   orders hataye, missing customer, negative amount, galat status aur galat
   date wale rows alag kiye. Amount bhi verify kiya: quantity × price +
   delivery − discount = total hona chahiye."
3. **Quarantine** — "Bad rows delete nahi kiye. Quarantine folder me reason
   ke saath rakhe hain, taaki pata chale data me problem kahan se aayi.
   Silent data loss production me dangerous hota hai."
4. **Gold (business layer)** — "Gold me ready-made aggregates hain — daily
   sales, restaurant performance, city performance. Power BI ko har baar
   heavy calculation nahi karni padti."
5. **Star schema** — "Azure SQL me ek fact table hai (fact_orders — har row
   ek order) aur teen dimension tables (date, customer, restaurant). Fact me
   numbers hote hain, dimensions me description. Isse queries fast aur
   simple hoti hain."
6. **ADF orchestration** — "Data Factory pipeline ko chalata hai: pehle Copy
   activity se ingest, phir Mapping Data Flow se cleaning, phir staging se
   stored procedure ke through star schema load. Daily 2 baje ka trigger
   laga hai, aur load idempotent hai — dobara run karne se duplicate nahi
   banta."
7. **Security** — "SQL ka connection string code me nahi hai. Key Vault me
   hai, aur Data Factory apni managed identity se use padhta hai. Storage
   ke liye bhi keys nahi, managed identity ko role diya hai."
8. **Honest limit (agar poochhein)** — "Data synthetic hai, maine khud
   generate kiya hai taaki pipeline test ho sake. Pipeline locally fully
   tested hai; Azure resources ke Bicep aur ADF definitions ready hain,
   live deployment mera next step hai." — Ye honesty interview me plus
   point hai, minus nahi.

**Common follow-up questions to prepare:**

- *Incremental load kaise karoge?* → Watermark column (last loaded date)
  rakho, ADF Lookup activity se last date padho, sirf uske baad ka data copy
  karo.
- *Pipeline fail ho jaye to?* → Activity retries, phir alert (Azure Monitor
  / email). Bronze raw hai isliye re-run safe hai, load idempotent hai.
- *Data bahut bada ho jaye to?* → Silver/gold Parquet format, fact table
  date se partition, Data Flow compute scale-up, ya Databricks/PySpark.
- *SCD Type 2 kahan lagega?* → Customer ka city change ho to dim_customer
  me purani row band karke nayi row — history maintain rehti hai.
