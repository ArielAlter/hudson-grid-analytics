# Deploy HudsonGrid Analytics

## GitHub

Use an authenticated GitHub CLI with repository and workflow permissions. From this repository, run:

```bash
gh auth login --hostname github.com --git-protocol https --web --scopes workflow
bash scripts/publish.sh
```

If the CLI is installed outside PATH, supply its path through GH_BIN. The script reuses origin or the authenticated owner's existing hudson-grid-analytics repository, requires public visibility, preserves commits, pushes main, sets topics and confirms the GitHub commit SHA. It configures Git's GitHub credential helper. A divergent remote will require reconciliation.

## Streamlit Community Cloud

1. Sign in at [Community Cloud](https://share.streamlit.io/) and connect the GitHub account that owns the repository. Select **Create app → Yup, I have an app**.
2. Select the public repository, branch **main**, file **app/Home.py**. In advanced settings choose **Python 3.12**. If desired, set the non-secret setting `GITHUB_REPOSITORY = "owner/hudson-grid-analytics"` in the TOML settings using the real owner to override the About-page repository link for a fork. No API credentials are required.
3. Choose a free subdomain, deploy, and check the app sharing settings for public access. Open the assigned HTTPS URL in a signed-out private browser window. Change the region on the overview and run a winter storm simulation. Record the verified URL near the top of the README as **Launch Live Dashboard**.

The host reads the committed SQLite snapshot on startup and caches queries and model deserialization. The model file comes exclusively from the trusted build. All predictions and boundaries work offline. Source availability probes and the downloaded Folium basemap use network access. The national archive is only needed for an explicit source refresh. The study is frozen to 2022, so scheduled CI revalidates the snapshot and dependency advisories. Source re-downloads are opt-in.

For an automated check of a deployed build, set HUDSON_TEST_URL to the verified HTTPS origin and run tests/browser_smoke.py from a checkout with development dependencies and Playwright Chromium installed. It creates a fresh browser context without account cookies. This exercises the same page paths used for local QA.

The included Dockerfile supports other Python-capable hosts. A permanent public address, visitor access and free-tier availability depend on the hosting account and provider. [Official Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
