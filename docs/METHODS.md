# Architecture and model evaluation

## Architecture

```mermaid
flowchart LR
  N[NOAA Storm Events] --> C
  O[ORNL EAGLE-I] --> C[Cached regional extracts]
  W[Open-Meteo ERA5] --> C
  C --> D[Validate and align local dates]
  D --> F[Lagged weather features]
  F --> T[Temporal validation and model fit]
  T --> S[(SQLite snapshot)]
  D --> S
  S --> A[Cached Streamlit dashboard]
  A --> L[Storm Simulation Lab and local attributions]
  T --> P[Power BI CSV exports]
  D --> P
```

```mermaid
erDiagram
  GEOGRAPHIC_REGIONS ||--o{ WEATHER_OBSERVATIONS : samples
  GEOGRAPHIC_REGIONS ||--o{ STORM_EVENTS : contains
  GEOGRAPHIC_REGIONS ||--o{ OUTAGE_DAYS : reports
  GEOGRAPHIC_REGIONS ||--o{ RISK_PREDICTIONS : receives
  RISK_PREDICTIONS ||--|| MAINTENANCE_PRIORITIES : informs
  GEOGRAPHIC_REGIONS { text fips PK }
  WEATHER_OBSERVATIONS { text fips PK,FK
    text date PK }
  OUTAGE_DAYS { text fips PK,FK
    text date PK
    int peak
    int samples }
  RISK_PREDICTIONS { text fips PK,FK
    text date PK
    real probability }
  MAINTENANCE_PRIORITIES { text fips PK,FK
    text date PK,FK
    real score }
  MODEL_PERFORMANCE { text model PK
    real recall
    real precision }
  BUILD_INFO { text report
    blob pipeline }
```

**Stack** · Python, Pandas, NumPy, scikit-learn, SQLite, public HTTP APIs, Streamlit, Plotly, Folium, Power BI-compatible DAX and Power Query, Git, GitHub Actions and Pytest.

## Data and model decisions

EAGLE-I generally omits zero-outage snapshots. The regional extract includes some explicit zeros, which are retained. A blank interval can also be a collection gap. Training and evaluation exclude 98 county-days with no observations. The model estimates the probability of a **recorded** threshold crossing conditional on a reporting day. County totals cover multiple utilities, and weather-related features cannot establish outage cause. Restoration duration is unavailable. [Data sources, attribution and limitations](DATA.md)

The seven features are previous-day mean temperature, maximum wind, maximum gust, total precipitation, snowfall, and sine/cosine of the target day of year. January–September supplies 2,106 training rows. All counties from each date stay together in three expanding validation windows separated by a one-day gap. Median imputation and scaling are fitted within each fold. Two hyperparameter settings per learned model are compared. The training-fold cutoff minimizes **2 × misses + false alerts**, with average precision breaking model-selection ties. Stakeholders have not validated these illustrative costs.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | Average precision | PR-AUC¹ | Brier ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Prevalence | .424 | .424 | 1.000 | .595 | .500 | .424 | .712 | .248 |
| Logistic regression | .424 | .424 | 1.000 | .595 | .608 | .535 | .532 | .238 |
| **Random forest** | **.585** | **.511** | **.473** | **.491** | **.610** | **.537** | **.534** | **.234** |
| Gradient boosting | .424 | .424 | 1.000 | .595 | .619 | .551 | .553 | .233 |

¹ Trapezoidal PR-AUC interpolates between curve points. With only one distinct baseline score, its value is optimistic. Average precision gives the prevalence baseline of 0.424.

**What the holdout showed.** The forest won the validation cost comparison, 753 versus 757 for the prevalence baseline. At the frozen 0.430 cutoff, it recorded 142 true positives, 136 false positives, 158 false negatives and 272 true negatives. Holdout cost was **452** versus **408** for flagging every day. This is a useful ranking experiment with a weak alert policy. Color bands at 25%, 50% and 75% are display conventions independent of the learned alert cutoff. [Full precision metrics](../powerbi/model_performance.csv)
