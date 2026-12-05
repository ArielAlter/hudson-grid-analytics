# HudsonGrid Analytics · Ariel Alter

## Project description

An independent portfolio project for utility analytics and IT interviews. HudsonGrid combines public county outage counts and reanalysis weather into a reproducible SQLite database, a browser dashboard and a Power BI reporting package. The analysis asks whether yesterday’s weather helps identify a county-day whose recorded peak reaches 100 customers out.

## Résumé bullets

- Built a Python and SQLite ETL pipeline integrating 127,550 outage snapshots with daily weather across eight Hudson Valley counties, producing 2,814 labeled county-days.
- Compared logistic regression, random forest and gradient boosting against a prevalence baseline using expanding-window validation and a 708-row chronological holdout. The selected random forest achieved 0.610 ROC-AUC and 51.1% precision.
- Implemented eight Streamlit views and seven Power BI-ready exports, with automated tests for data quality, time alignment, inference and database consistency.

## 30-second pitch

“I wanted to understand what a utility analyst can responsibly infer from public outage data. HudsonGrid joins eight counties of outage observations with weather and lets a user review historical risk, test weather scenarios and inspect data quality. The model improved alert precision but missed more than half the threshold days. My main engineering decision was keeping missing observations visible, so the dashboard shows both the estimate and its limits.”

## Two-minute technical explanation

“I started with a question that the source could answer. EAGLE-I reports the number of customers without power in a county at sampled times. It cannot tell me how long an individual customer waited or which utility caused the interruption. I used the daily recorded peak and chose a 100-customer threshold. I converted timestamps to New York time before grouping them, including across daylight saving changes. A day with no observations stayed unlabeled.

“I joined each target day with the preceding calendar day’s ERA5 temperature, wind, gust, precipitation and snowfall. All counties from a given date stayed together in the same fold. I compared three classifiers with a prevalence baseline, tuned on three expanding windows, and selected an alert cutoff using a two-to-one cost for misses. I then evaluated the frozen choices on October through December.

“The random forest correctly flagged 142 of 300 positive holdout county-days. Its ranking was better than chance, but its weighted alert cost was higher than the baseline’s on those dates. That result belongs in the interface alongside the map. A real pilot would need more years, archived issue-time weather and a utility partner to define the cost of a missed alert.

“On the IT side, I packaged the database and trained pipeline together so the dashboard can start offline. Referential integrity checks, reproducible exports, a dependency audit workflow and browser smoke tests help catch failures before anyone uses the results.”

## Technical interview practice

1. **Why daily peaks?** Quarter-hour observations provide a concurrent count. Taking a maximum preserves the largest recorded exposure without repeatedly counting the same interruption.
2. **Why discard days without reports?** The source cannot distinguish zero from missing. Adding zeros would silently change the target and the estimated prevalence.
3. **Why convert timestamps before aggregating?** Near midnight a UTC reading can belong to the preceding local date. The weather and outcome need the same local calendar.
4. **How did you prevent leakage?** Features use the previous calendar day. Preprocessing is fitted inside each fold, all counties share date boundaries, and holdout outcomes do not enter the ranking history.
5. **Why compare average precision and ROC-AUC?** ROC-AUC measures positive-negative ranking. Average precision describes precision across recall levels and should be interpreted relative to class prevalence.
6. **What does the baseline do?** It predicts the training prevalence everywhere. Under the chosen validation cost its threshold flags every holdout case.
7. **What failed to generalize?** At its validation-selected cutoff the forest missed 158 threshold days. The assumed holdout cost was 452 versus 408 for the baseline.
8. **What is a calibration check?** Group similar estimates and compare estimated probability with observed frequency. Sparse bins and shared storms make one season of results uncertain.
9. **Why SQLite?** The regional sample fits in one portable file. Compound keys enforce the county-day grain and read-only access keeps recruiter sessions reproducible.
10. **How do you investigate a suspicious chart?** Check its grain, active filters, source coverage and date convention, then reproduce the calculation in SQL and compare the exported fact table.

## Behavioral interview practice

Use these project-specific examples in your own words. Add personal experiences only if they happened.

1. **Describe a trade-off.** “I chose broad county coverage because the public data supported it. I explicitly showed that a county overlaps multiple utilities.”
2. **How did you handle uncertainty?** “I kept the duration measure blank and explained why snapshot spacing cannot yield restoration time.”
3. **How would you communicate disappointing results?** “I would show both precision and missed days, then put the baseline beside the model under the same cost assumption.”
4. **How did you prioritize?** “I made the offline database and model work first. Then I connected the dashboard and made Power BI consume the same exported facts.”
5. **How would you work with a utility stakeholder?** “I would ask what decision an alert changes, what information is available at that time and how expensive a missed alert is. Those answers determine the target and threshold.”

## Internship relevance

For a Data Analytics internship, the project demonstrates SQL, data profiling, metric design, model comparison and communicating uncertainty. For an IT internship, it demonstrates reproducible environments, API failure handling, validation, read-only application access and automated checks. Its geography follows Central Hudson’s public service-area description. Central Hudson did not sponsor or validate the project.

