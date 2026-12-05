# HudsonGrid Analytics

**Can yesterday’s weather help identify a Hudson Valley county-day with at least 100 customers without power?** HudsonGrid turns public outage snapshots and weather history into an interactive risk assessment. A recruiter can explore seven dashboard pages without installing Power BI or providing API credentials.

![Python 3.12](https://img.shields.io/badge/Python-3.12-285878) ![SQLite](https://img.shields.io/badge/SQL-SQLite-285878) ![Streamlit](https://img.shields.io/badge/UI-Streamlit-16757a) ![Scikit-learn](https://img.shields.io/badge/ML-scikit--learn-16757a) ![Pytest](https://img.shields.io/badge/tests-pytest-35755d) ![MIT code license](https://img.shields.io/badge/code_license-MIT-546a73)

**Ariel Alter** · Independent portfolio project. Central Hudson did not sponsor, endorse or validate this analysis.

![Executive overview of the working HudsonGrid dashboard](screenshots/overview.png)

| Coverage | Observed exposure | Held-out evaluation |
|---|---|---|
| 8 counties overlapping Central Hudson’s electric territory | 127,550 usable snapshots → 2,814 reporting county-days | 708 labeled county-days, October 1–December 30, 2022 |
| Albany, Columbia, Dutchess, Greene, Orange, Putnam, Sullivan and Ulster | 1,317 county-days reached the 100-customer threshold | Random forest ROC-AUC **0.610**, precision **51.1%**, recall **47.3%** |

## Explore the dashboard

Start on **Executive overview**, then move the date slider. **Geographic risk** lets you inspect prior-day weather, county history and a downloadable Folium map. **Outage history** compares county, month, season and NOAA storm-event exposure. In **Risk assessment**, vary the weather and inspect one-input sensitivity. **Maintenance priorities** shows how probability, prior frequency and customer impact contribute to county review priority. **Model performance** and **System health** expose the evaluation, data coverage and pipeline checks behind the numbers.

Utility planners weigh missed disruptions against unnecessary preparation. This demonstration makes those costs explicit. Its county-level prioritization can support discussion of vegetation inspection, infrastructure review and storm readiness. Field decisions require asset condition, verified forecasts and engineering judgment.

## Run locally

Use Python 3.12. From the repository directory on macOS or Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app/Home.py
```

Open the local address printed by Streamlit. On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. The committed SQLite snapshot is under 1 MB. It contains everything needed for the first session. A container alternative is `docker build -t hudson-grid .` followed by `docker run --rm -p 8501:8501 hudson-grid`.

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
  S --> A[Streamlit dashboard]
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

EAGLE-I generally omits zero-outage snapshots. The regional extract includes some explicit zeros, which are retained. A blank interval can also be a collection gap. Training and evaluation exclude 98 county-days with no observations. The model estimates the probability of a **recorded** threshold crossing conditional on a reporting day. County totals cover multiple utilities, and weather-related features cannot establish outage cause. Restoration duration is unavailable. [Data sources, attribution and limitations](docs/DATA.md)

The seven features are previous-day mean temperature, maximum wind, maximum gust, total precipitation, snowfall, and sine/cosine of the target day of year. January–September supplies 2,106 training rows. All counties from each date stay together in three expanding validation windows separated by a one-day gap. Median imputation and scaling are fitted within each fold. Two hyperparameter settings per learned model are compared. The training-fold cutoff minimizes **2 × misses + false alerts**, with average precision breaking model-selection ties. Stakeholders have not validated these illustrative costs.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | Average precision | PR-AUC¹ | Brier ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Prevalence | .424 | .424 | 1.000 | .595 | .500 | .424 | .712 | .248 |
| Logistic regression | .424 | .424 | 1.000 | .595 | .608 | .535 | .532 | .238 |
| **Random forest** | **.585** | **.511** | **.473** | **.491** | **.610** | **.537** | **.534** | **.234** |
| Gradient boosting | .424 | .424 | 1.000 | .595 | .619 | .551 | .553 | .233 |

¹ Trapezoidal PR-AUC interpolates between curve points. With only one distinct baseline score, its value is optimistic. Average precision gives the prevalence baseline of 0.424.

**What the holdout showed.** The forest won the validation cost comparison, 753 versus 757 for the prevalence baseline. At the frozen 0.430 cutoff, it recorded 142 true positives, 136 false positives, 158 false negatives and 272 true negatives. Holdout cost was **452** versus **408** for flagging every day. This is a useful ranking experiment with a weak alert policy. Color bands at 25%, 50% and 75% are display conventions independent of the learned alert cutoff. [Full precision metrics](powerbi/model_performance.csv)

## Inspect and reproduce

```bash
python -m pip install -r requirements-dev.txt
python -m src.refresh              # rebuild from offline extracts, train, export and validate
python -m src.validate             # reconcile SQL, seven CSVs and saved probabilities
python -m pytest -q
ruff check .
```

Use `python -m src.refresh --force` for a network refresh from the pinned 2022 sources. The annual national download is about 1.19 GB. The refresh lock prevents overlapping refresh jobs. Following an abrupt termination, verify its recorded PID has stopped before removing `data/processed/refresh.lock`. The app displays the last completed database while a new one builds. [Collection details](docs/DATA.md)

To query the bundled database, run `sqlite3 data/processed/hudson.sqlite < database/queries.sql`. For example:

```sql
SELECT county, COUNT(*) AS reporting_days, ROUND(AVG(peak >= 100),3) AS frequency
FROM outage_days JOIN geographic_regions USING (fips)
GROUP BY county ORDER BY frequency DESC;
```

- [Exploratory notebook](notebooks/exposure.ipynb) · Coverage, class balance and weather associations.
- [Power BI build guide](powerbi/README.md) · Import steps, relationships, report wireframe, DAX, theme and an HTML preview generated from the actual exports.
- [Career summary](docs/CAREER_SUMMARY.md) · Résumé bullets, project pitches and interview questions.
- [Dashboard screenshots](screenshots/) · Captured from all seven pages using headless Chrome.

## Security and verification

The app opens SQLite read-only and uses bundled, trusted model artifacts. Joblib can execute code when deserializing, so restrict write access to the repository and deployment pipeline. SQL inserts bind values. Generated identifiers come only from internal schemas. Validated inputs, bounded HTTP timeouts, retry/backoff and a pinned source checksum protect the extraction path. Optional timeout configuration is documented in `.env.example`. Export it in your shell. Secrets, local environment files and virtual environments are excluded from Git and Docker.

Local verification passed 23 Pytest cases, seven browser page checks, a mobile-width layout check and reconciliation of 7,387 analytical records. The pinned runtime dependency audit reported no known advisories on December 4, 2026. GitHub Actions is configured to run lint, tests, a rebuild, artifact reconciliation and a dependency advisory check. Dependabot tracks pip and Actions releases. To reproduce browser verification, install the development requirements, run `python -m playwright install chromium`, start Streamlit on port 8518, then run `python tests/browser_smoke.py` from another shell. Supply `CHROME_PATH` to select a locally installed Chrome executable.

## Publish and deploy

From this Git repository, after installing and authenticating GitHub CLI:

```bash
gh auth login
gh repo create hudson-grid-analytics --public --source=. --remote=origin --push
```

If starting from a source ZIP, first run `git init -b main`, `git add .` and `git commit -m "Import HudsonGrid Analytics"`. In Streamlit Community Cloud select **Create app**, choose the published repository, branch **main**, entrypoint **app/Home.py** and Python **3.12** in advanced settings. Choose **Deploy**. Add the assigned public URL to this README after testing the hosted app. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Next validation milestones

Use multiple years and hold out entire storm seasons. Compare against county-specific climatology and outage persistence. Backtest with archived weather forecasts available at issue time. Obtain utility-specific incident and restoration labels before making claims about cause, duration, service performance or actionable maintenance needs.

Code is MIT licensed. Public datasets retain their source terms. [License](LICENSE) · [Data register](docs/DATA.md)

