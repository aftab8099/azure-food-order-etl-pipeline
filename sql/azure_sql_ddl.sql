/* ============================================================================
   Azure Food Order ETL - Azure SQL Database star schema (T-SQL)
   Run this once in Azure SQL Database (food_order_dw) after Bicep deployment.
   The local simulation uses the identical model in SQLite (src/load.py).
   ============================================================================ */

-- Staging table: ADF Copy activity lands silver rows here first.
IF OBJECT_ID('dbo.stg_orders', 'U') IS NULL
CREATE TABLE dbo.stg_orders (
    order_id       NVARCHAR(20)  NOT NULL,
    customer_id    NVARCHAR(20)  NOT NULL,
    restaurant_id  NVARCHAR(20)  NOT NULL,
    item_name      NVARCHAR(100) NOT NULL,
    quantity       INT           NOT NULL,
    unit_price     DECIMAL(10,2) NOT NULL,
    delivery_fee   DECIMAL(10,2) NOT NULL,
    discount       DECIMAL(10,2) NOT NULL,
    total_amount   DECIMAL(10,2) NOT NULL,
    status         NVARCHAR(20)  NOT NULL,
    payment_method NVARCHAR(20)  NOT NULL,
    order_date     DATE          NOT NULL,
    order_hour     INT           NOT NULL
);
GO

IF OBJECT_ID('dbo.dim_date', 'U') IS NULL
CREATE TABLE dbo.dim_date (
    date_key    INT PRIMARY KEY,          -- YYYYMMDD
    full_date   DATE         NOT NULL,
    day         INT          NOT NULL,
    month       INT          NOT NULL,
    month_name  NVARCHAR(20) NOT NULL,
    quarter     INT          NOT NULL,
    year        INT          NOT NULL,
    day_of_week NVARCHAR(20) NOT NULL,
    is_weekend  BIT          NOT NULL
);
GO

IF OBJECT_ID('dbo.dim_customer', 'U') IS NULL
CREATE TABLE dbo.dim_customer (
    customer_id   NVARCHAR(20)  PRIMARY KEY,
    customer_name NVARCHAR(100) NOT NULL,
    city          NVARCHAR(50)  NOT NULL,
    signup_date   DATE          NOT NULL
);
GO

IF OBJECT_ID('dbo.dim_restaurant', 'U') IS NULL
CREATE TABLE dbo.dim_restaurant (
    restaurant_id   NVARCHAR(20)  PRIMARY KEY,
    restaurant_name NVARCHAR(100) NOT NULL,
    city            NVARCHAR(50)  NOT NULL,
    cuisine         NVARCHAR(50)  NOT NULL,
    rating          DECIMAL(2,1)  NOT NULL
);
GO

/* Fact table.
   Partitioning note: at portfolio scale (thousands of rows) a plain clustered
   index is correct. If this grew to tens of millions of rows, partition by
   date_key range (monthly) so old months can be archived/switched out and
   date-filtered Power BI queries scan only the needed partitions. */
IF OBJECT_ID('dbo.fact_orders', 'U') IS NULL
CREATE TABLE dbo.fact_orders (
    order_id       NVARCHAR(20)  PRIMARY KEY,
    date_key       INT           NOT NULL REFERENCES dbo.dim_date(date_key),
    customer_id    NVARCHAR(20)  NOT NULL REFERENCES dbo.dim_customer(customer_id),
    restaurant_id  NVARCHAR(20)  NOT NULL REFERENCES dbo.dim_restaurant(restaurant_id),
    item_name      NVARCHAR(100) NOT NULL,
    quantity       INT           NOT NULL,
    unit_price     DECIMAL(10,2) NOT NULL,
    delivery_fee   DECIMAL(10,2) NOT NULL,
    discount       DECIMAL(10,2) NOT NULL,
    total_amount   DECIMAL(10,2) NOT NULL,
    status         NVARCHAR(20)  NOT NULL,
    payment_method NVARCHAR(20)  NOT NULL,
    order_hour     INT           NOT NULL
);
GO

CREATE INDEX IX_fact_orders_date       ON dbo.fact_orders(date_key);
CREATE INDEX IX_fact_orders_restaurant ON dbo.fact_orders(restaurant_id);
CREATE INDEX IX_fact_orders_status     ON dbo.fact_orders(status);
GO

/* Load procedure called by the ADF pipeline after the staging copy.
   Idempotent: re-running the same day does not duplicate fact rows. */
CREATE OR ALTER PROCEDURE dbo.usp_LoadStarSchema
    @RunDate DATE
AS
BEGIN
    SET NOCOUNT ON;

    -- Populate any missing dates from staging.
    INSERT INTO dbo.dim_date (date_key, full_date, day, month, month_name,
                              quarter, year, day_of_week, is_weekend)
    SELECT DISTINCT
        CAST(FORMAT(s.order_date, 'yyyyMMdd') AS INT),
        s.order_date,
        DAY(s.order_date),
        MONTH(s.order_date),
        DATENAME(MONTH, s.order_date),
        DATEPART(QUARTER, s.order_date),
        YEAR(s.order_date),
        DATENAME(WEEKDAY, s.order_date),
        CASE WHEN DATEPART(WEEKDAY, s.order_date) IN (1, 7) THEN 1 ELSE 0 END
    FROM dbo.stg_orders s
    WHERE NOT EXISTS (
        SELECT 1 FROM dbo.dim_date d WHERE d.full_date = s.order_date
    );

    -- Insert only orders not already loaded (safe re-runs / backfills).
    INSERT INTO dbo.fact_orders (order_id, date_key, customer_id, restaurant_id,
        item_name, quantity, unit_price, delivery_fee, discount, total_amount,
        status, payment_method, order_hour)
    SELECT s.order_id, CAST(FORMAT(s.order_date, 'yyyyMMdd') AS INT),
           s.customer_id, s.restaurant_id, s.item_name, s.quantity,
           s.unit_price, s.delivery_fee, s.discount, s.total_amount,
           s.status, s.payment_method, s.order_hour
    FROM dbo.stg_orders s
    WHERE NOT EXISTS (
        SELECT 1 FROM dbo.fact_orders f WHERE f.order_id = s.order_id
    );

    TRUNCATE TABLE dbo.stg_orders;
END;
GO
