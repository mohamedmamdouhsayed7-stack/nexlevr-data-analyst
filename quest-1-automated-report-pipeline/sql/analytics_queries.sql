-- SQL Analytics Queries executed against data/market_intel.db
-- Demonstrates CTEs, Window Functions (LAG, Rolling 7d AVG, RANK)

-- 1. Brand 7-day rolling momentum & latest day-over-day delta
WITH ordered_traffic AS (
    SELECT
        brand,
        segment,
        metric_date,
        views,
        LAG(views) OVER (PARTITION BY brand ORDER BY metric_date) AS prev_day_views,
        ROUND(
            AVG(views) OVER (
                PARTITION BY brand
                ORDER BY metric_date
                ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
            ),
            1
        ) AS rolling_7d_avg
    FROM brand_traffic_daily
),
latest_date AS (
    SELECT MAX(metric_date) AS max_date FROM brand_traffic_daily
)
SELECT
    o.brand,
    o.segment,
    o.metric_date,
    o.views AS latest_views,
    o.rolling_7d_avg,
    ROUND(
        CASE WHEN o.prev_day_views > 0
             THEN ((o.views - o.prev_day_views) * 100.0 / o.prev_day_views)
             ELSE 0.0
        END,
        2
    ) AS dod_change_pct,
    RANK() OVER (ORDER BY o.rolling_7d_avg DESC) AS momentum_rank
FROM ordered_traffic o
JOIN latest_date l ON o.metric_date = l.max_date
ORDER BY momentum_rank ASC;

-- 2. FX currency spread & latest rate ranking across lookback window
WITH fx_stats AS (
    SELECT
        target_currency,
        MIN(rate) AS period_low,
        MAX(rate) AS period_high,
        ROUND(AVG(rate), 4) AS period_avg,
        MAX(rate_date) AS latest_date
    FROM fx_rates_daily
    GROUP BY target_currency
)
SELECT
    f.target_currency,
    d.rate AS latest_rate,
    f.period_avg,
    ROUND(((f.period_high - f.period_low) / f.period_avg) * 100.0, 2) AS range_spread_pct
FROM fx_stats f
JOIN fx_rates_daily d
  ON d.target_currency = f.target_currency
 AND d.rate_date = f.latest_date
ORDER BY range_spread_pct DESC;
