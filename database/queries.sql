-- County vulnerability among reporting days, ranked by observed frequency.
WITH rates AS (
  SELECT fips, count(*) AS reporting_days, avg(peak >= 100) AS frequency
  FROM outage_days GROUP BY fips
)
SELECT county, reporting_days, frequency, dense_rank() OVER (ORDER BY frequency DESC) AS rank
FROM rates JOIN geographic_regions USING(fips) ORDER BY rank;

-- Monthly trend and change from previous month.
WITH monthly AS (
 SELECT substr(date,1,7) AS month, avg(peak >= 100) AS frequency
 FROM outage_days GROUP BY month
)
SELECT *, frequency-lag(frequency) OVER (ORDER BY month) AS change FROM monthly;

-- Meteorological seasons.
SELECT CASE WHEN strftime('%m',date) IN ('12','01','02') THEN 'Winter'
 WHEN strftime('%m',date) BETWEEN '03' AND '05' THEN 'Spring'
 WHEN strftime('%m',date) BETWEEN '06' AND '08' THEN 'Summer' ELSE 'Autumn' END AS season,
 count(*) AS reporting_days, avg(peak >= 100) AS frequency FROM outage_days GROUP BY season;
