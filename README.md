# HudsonGrid Analytics

![HudsonGrid Analytics banner](app/assets/banner.png)

Explore how Hudson Valley counties experienced power outages during 2022, and how changing the weather inputs affects estimated outage risk. HudsonGrid brings recorded customer counts, weather history and storm reports into one dashboard.

**[▶ Watch the 45-second product tour](https://arielalter.github.io/hudson-grid-analytics/)** · [Run locally](#run-locally) · [Data sources](docs/DATA.md) · [Model evaluation](docs/METHODS.md)

Developed by **Ariel Alter**. Independent project, unaffiliated with Central Hudson Gas & Electric.

[![Watch the product tour: executive overview with county risk estimates and rankings](screenshots/overview.png)](https://arielalter.github.io/hudson-grid-analytics/)

## Explore a county-day

In **Geographic risk**, select **Dutchess County** and **December 23, 2022**. Using the previous day’s weather, the model estimated a **57.5% probability** that at least 100 customers would be without power at the same time. Across 96 observations that day, the recorded peak was **7,060 customers**.

Open **Storm Simulation Lab** with the same county and reference date. Select **Winter storm** to compare a hypothetical weather pattern with the recorded conditions. The contribution chart shows how much each weather input changed the estimate.

## What the dashboard measures

| Question | Where to look |
|---|---|
| Which counties crossed the 100-customer threshold most often? | **Outage history** compares frequency by county, month and season. |
| Which areas warrant a preparedness review under the selected conditions? | **Executive overview** and **Maintenance priorities** show the county rankings and their inputs. |
| How reliable are the estimates? | **Model performance** compares four models. **System health** shows missing observations and archive coverage. |

The archive contains **127,550 outage observations across eight counties**, aggregated into **2,814 reporting county-days**. County totals include multiple utilities. A threshold day measures recorded exposure and can include an incident that began the previous day.

On 708 held-out county-days, the selected random forest achieved **51.1% precision and 47.3% recall**. It detected 142 of 300 threshold days. Under the study’s two-to-one cost for missed alerts, flagging every day had a lower holdout cost. [Evaluation and limitations](docs/METHODS.md)

## Run locally

Use Python 3.12. From the repository directory on macOS or Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app/Home.py
```

Open the local address printed by Streamlit. On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. The committed SQLite snapshot is under 1 MB. It contains everything needed for the first session. A container alternative is `docker build -t hudson-grid .` followed by `docker run --rm -p 8501:8501 hudson-grid`.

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
- [Dashboard screenshots](screenshots/) · Captured from all eight pages using headless Chrome.

## Security and verification

The app opens SQLite read-only and uses bundled, trusted model artifacts. Joblib can execute code when deserializing, so restrict write access to the repository and deployment pipeline. SQL inserts bind values. Generated identifiers come only from internal schemas. Validated inputs, bounded HTTP timeouts, retry/backoff and a pinned source checksum protect the extraction path. Optional timeout configuration is documented in `.env.example`. Export it in your shell. Secrets, local environment files and virtual environments are excluded from Git and Docker.

Local verification passed 30 Pytest cases, eight browser page checks, a mobile-width layout check and reconciliation of 7,387 analytical records. The pinned runtime dependency audit reported no known advisories on December 4, 2026. GitHub Actions is configured to run lint, tests, a rebuild, artifact reconciliation and a dependency advisory check. Dependabot tracks pip and Actions releases. To reproduce browser verification, install the development requirements, run `python -m playwright install chromium`, start Streamlit on port 8518, then run `python tests/browser_smoke.py` from another shell. Supply `CHROME_PATH` to select a locally installed Chrome executable.

## Publish and deploy

The repository includes a publication script that verifies the remote commit and a Python 3.12 Streamlit Community Cloud deployment guide. [Publish and verify public access](docs/DEPLOY.md)

## Next validation milestones

Use multiple years and hold out entire storm seasons. Compare against county-specific climatology and outage persistence. Backtest with archived weather forecasts available at issue time. Obtain utility-specific incident and restoration labels before making claims about cause, duration, service performance or actionable maintenance needs.

Code is MIT licensed. Public datasets retain their source terms. [License](LICENSE) · [Data register](docs/DATA.md)

