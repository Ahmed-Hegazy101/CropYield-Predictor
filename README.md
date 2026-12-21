# CropYield Predictor

CropYield Predictor is a machine-learning-powered crop decision-support web application. It uses a trained LightGBM regression model to estimate crop yields for a selected agricultural region and a user-defined combination of soil, weather, and farming conditions. The FastAPI backend serves the model predictions through a responsive frontend built with HTML, CSS, and vanilla JavaScript.

The prediction target is **Yield**, reported in **kg/ha**. The application compares each crop's prediction with that same crop's historical average yield in the selected region. This crop-specific comparison helps identify which crops are expected to benefit most from the selected conditions, instead of automatically favoring crops that naturally tend to have higher absolute yields.

> **Public alpha:** The first public prototype is deployed on PythonAnywhere and is available at **[https://cropyieldpredictor.codes/](https://cropyieldpredictor.codes/)**. This is an early test release of the application and its model-backed workflow.

## Main Features

- **Crop-yield estimation:** Generate machine-learning predictions for every crop supported by the saved model under the selected conditions.
- **Crop-specific suitability ranking:** Rank crops by their predicted yield improvement relative to their own historical average for the selected region.
- **Regional selection:** Choose from the regions supported by the model and start with the corresponding default growing conditions.
- **Editable field conditions:** Adjust soil type, temperature, rainfall, humidity, pH, nutrients, fertilizer, and pesticide inputs.
- **Scenario comparison:** Compare two to four different sets of growing conditions side by side.
- **Account management:** Register, verify an email address, sign in, and sign out.
- **Private prediction history:** Save predictions and review the conditions and results associated with the signed-in account.

## How It Works

1. The user selects an agricultural region.
2. The application loads the region's default soil, weather, and agricultural input values, along with the available model options.
3. The user can keep the defaults or adjust the supported conditions to create a scenario.
4. The backend prepares a model input for each supported crop. Each input combines the selected regional conditions with crop-specific information, such as its growing season and historical features.
5. The trained LightGBM model estimates the yield of each crop under the selected conditions.
6. The application compares each prediction with that crop's own historical mean yield for the same region, then ranks the crops by their percentage improvement over that reference.
7. The highest-ranked crop is presented as the crop with the strongest predicted performance relative to its own regional history. The complete ranking and scenario details are also returned and, for signed-in users, saved to private prediction history.

### Why the Ranking Is Crop-Specific

Raw yield values are not always a fair way to compare different crops. Some crops naturally produce much larger weights per hectare than others. For example, a crop such as sugarcane may have a high absolute yield because of its characteristics, even when the selected conditions do not represent an especially strong environment for it.

CropYield Predictor addresses this by comparing each crop against its **own historical yield baseline in the selected region**. The ranking focuses on how much the model expects a crop to improve under the chosen conditions, relative to what is typical for that same crop and region.

The percentage comparison is calculated as:

\[
\text{Improvement (\%)} = \frac{\text{Predicted yield} - \text{Historical mean yield for the same crop and region}}{\text{Historical mean yield for the same crop and region}} \times 100
\]

Crops are ranked from the greatest percentage improvement to the smallest. This makes the ranking a more useful indicator of **which crops appear best suited to the selected conditions**, rather than simply which crops usually have the largest yield values. When a crop has no available local historical benchmark, it is placed after crops with a valid benchmark. If no local benchmarks are available for the result set, the application falls back to ranking by predicted yield.

## Technology Stack

| Area | Technologies |
|---|---|
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Machine learning and data processing | LightGBM, NumPy, pandas, scikit-learn, joblib |
| Frontend | HTML, CSS, vanilla JavaScript |
| Persistence | SQLite for user accounts, sessions, and prediction history |
| Testing | pytest, FastAPI TestClient |
| Initial public hosting | PythonAnywhere |

## Model and Data

The web application uses a **trained and saved LightGBM regression model**. The backend loads the model and its supporting files when the application starts; it does not retrain the model for every user request. For each prediction, it prepares crop-specific feature data from the selected region, the user's input conditions, and the model's historical lookup features, then runs the model to estimate yield.

The FastAPI runtime uses the following files from `notebooks/`:

| File | Purpose |
|---|---|
| `notebooks/artifacts/crop_yield_model.joblib` | Saved LightGBM model, feature definitions, categories, and inference metadata |
| `notebooks/artifacts/region_defaults.csv` | Default growing-condition values for supported regions |
| `notebooks/artifacts/history_lookup.csv` | Historical crop-and-region features used during inference and for benchmark fallback |
| `notebooks/artifacts/yield_benchmark_lookup.csv` | Crop-and-region historical yield benchmarks, when provided as a separate artifact |
| `notebooks/artifacts/model_metrics.json` | Model metrics exposed through application metadata |
| `notebooks/data/crop_yield_dataset.csv` | Source dataset used to derive observed numeric input ranges and historical coverage |

The currently documented model artifact exposes **309 regions**, **21 crop options**, and **6 soil-type options**. The available historical data used by the current model and benchmark workflow extends through **2017**.

The model is doing more than retrieving and displaying stored yield records: it applies the patterns learned during model training to the selected combination of inputs to produce a new estimate for each supported crop. Historical averages are used as a crop-specific reference for interpreting and ranking those predictions.

## Repository Structure

```text
CropYield-Predictor/
├── app.py                         # Original Streamlit application
├── requirements.txt               # Dependencies for the original Streamlit workflow
├── backend/
│   ├── requirements.txt           # Dependencies for the FastAPI web application
│   └── app/
│       ├── api/                   # FastAPI API routes
│       ├── core/                  # Application configuration and paths
│       ├── schemas/               # Pydantic request and response schemas
│       └── services/              # Authentication, database, model, and ranking logic
├── frontend/                      # HTML, CSS, and JavaScript client
├── notebooks/
│   ├── artifacts/                 # Saved model and supporting lookup files
│   └── data/                      # Dataset used by the model workflow
├── tests/                          # API and model baseline tests
├── docs/
│   ├── screenshots/               # Application screenshots
│   ├── ARCHITECTURE.md            # System architecture
│   ├── USER_GUIDE.md              # Application usage guide
│   └── API_DOCUMENTATION.md       # API endpoints and request/response formats
├── Dockerfile
└── README.md
```

The repository retains the original Streamlit application. The current public web application described in this README uses the FastAPI backend and the frontend in `frontend/`.

## Installation and Local Development

Clone the repository and run commands from its root directory:

```bash
git clone https://github.com/Ahmed-Hegazy101/CropYield-Predictor.git
cd CropYield-Predictor
```

Create and activate a virtual environment.

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install dependencies for the FastAPI web application

The current web application uses the dependencies listed in `backend/requirements.txt`:

```bash
python -m pip install -r backend/requirements.txt
```

### Install dependencies for the original Streamlit application

The repository's root `requirements.txt` is for the original Streamlit workflow. Install it when you intend to run that application:

```bash
python -m pip install -r requirements.txt
```

These two requirements files serve different application workflows; the FastAPI web application uses `backend/requirements.txt`.

### Run the FastAPI application

From the repository root, with the FastAPI dependencies installed:

```bash
uvicorn backend.app.main:app --reload
```

Open the application at [http://127.0.0.1:8000](http://127.0.0.1:8000). The interactive API reference is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Configuration

The application uses environment variables for deployment-specific settings. Important settings include:

| Variable | Purpose |
|---|---|
| `APP_ENV` | Selects the application environment, such as development or production |
| `APP_SECRET` | Private application secret used for security-sensitive operations |
| `CROPYIELD_DATABASE_PATH` | SQLite database location |
| `SMTP_HOST` | SMTP server hostname |
| `SMTP_PORT` | SMTP server port |
| `SMTP_USERNAME` | SMTP authentication username |
| `SMTP_PASSWORD` | SMTP authentication password |
| `SMTP_SENDER` | Sender address used for verification emails |
| `SMTP_USE_SSL` | Enables the configured SMTP SSL mode |


## API Overview

The backend exposes REST API endpoints through FastAPI. The interactive API reference is available at `/docs` while the application is running.

### Health and prediction endpoints

| Method | Endpoint | Description | Authentication |
|---|---|---|---|
| `GET` | `/api/health` | Reports API and model-runtime health. | No |
| `GET` | `/api/metadata` | Returns supported regions and crops, regional defaults, input-field metadata, model metrics, and ranking details. | Yes |
| `POST` | `/api/predict` | Estimates yields and ranks supported crops for a region and optional input overrides. | Yes |
| `GET` | `/api/history` | Retrieves the signed-in user's saved prediction history. | Yes |

### Account endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/signup` | Creates an account and initiates email verification. |
| `POST` | `/api/auth/verify-email` | Verifies an email address using the verification code. |
| `POST` | `/api/auth/resend-verification` | Requests another email-verification code. |
| `POST` | `/api/auth/login` | Authenticates a verified account. |
| `GET` | `/api/auth/me` | Returns the current authenticated user. |
| `POST` | `/api/auth/logout` | Ends the current session. |

Protected endpoints use the `crop_session` HTTP-only session cookie. The cookie uses `SameSite=Lax` and is marked `Secure` when `APP_ENV=production`.

## Prediction Inputs

A prediction starts with the selected region's stored defaults. Users can optionally override supported values, including:

- `temperature`
- `rainfall`
- `humidity`
- `soil_type`
- `ph`
- `nitrogen`
- `phosphorus`
- `potassium`
- `fertilizer`
- `pesticide`

The available regions, crops, soil categories, and accepted numeric ranges are determined by the saved model artifacts and source dataset. Unsupported categories, unknown fields, non-finite numbers, and out-of-range values are rejected by the backend.

The prediction target is `Yield`, and the reported unit is `kg/ha`.

## Scenario Comparison

The **Compare field conditions** workflow allows users to compare between two and four different scenarios. A scenario consists of a selected region and its growing-condition inputs.

- At least two scenarios are required, and no more than four can be compared at once.
- Duplicate scenarios are not accepted.
- Results include each scenario's top-ranked crop and a side-by-side comparison of predicted yields and crop-specific performance against historical benchmarks.
- Each completed scenario prediction is saved separately in the signed-in user's private history.

## Run with Docker

Docker can be used to run the FastAPI backend, frontend, and saved LightGBM model together. The Docker image installs the FastAPI dependencies from `backend/requirements.txt`.

### 1. Create an environment file

Create a file named `.env` in the repository root and add the deployment settings required by your environment. At minimum, set `APP_ENV` and a strong `APP_SECRET`. Configure the `SMTP_*` variables when account-verification emails must be delivered through SMTP.

Generate a secret key:

```bash
openssl rand -hex 32
```

Copy the generated value into `APP_SECRET` in `.env`. For local development, `APP_ENV=development` is sufficient. Never commit `.env` or real credentials to the repository.

### 2. Build the image

```bash
docker build -t cropyield .
```

### 3. Run the container

```bash
docker volume create cropyield-data

docker run -d \
  --name cropyield \
  --restart unless-stopped \
  -p 8000:8000 \
  --env-file .env \
  -v cropyield-data:/data \
  cropyield
```

The named volume stores the SQLite database, including user accounts and prediction history, so the data survives container restarts and image rebuilds.

### 4. Verify the application

```bash
curl http://127.0.0.1:8000/api/health
```

Expected response:

```json
{
  "status": "ok",
  "model_loaded": true
}
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

### Updating the Docker deployment

After changing code or dependencies, rebuild the image and recreate the container:

```bash
docker build -t cropyield .
docker rm -f cropyield

docker run -d \
  --name cropyield \
  --restart unless-stopped \
  -p 8000:8000 \
  --env-file .env \
  -v cropyield-data:/data \
  cropyield
```

Changing only `.env` does not require rebuilding the image, but the container must be recreated to load the updated values.

### Useful Docker commands

```bash
docker logs -f cropyield
docker ps --filter name=cropyield
docker stop cropyield
docker start cropyield
```

## Screenshots

The following screenshots illustrate the main application workflows.

### Sign In

![CropYield sign-in screen](docs/screenshots/signin.png)

### Email Verification

![CropYield email verification screen](docs/screenshots/email-verification.png)

### Prediction Dashboard

![CropYield prediction dashboard](docs/screenshots/prediction-dashboard.png)

### Prediction Results

![CropYield prediction results](docs/screenshots/prediction-results.png)

### Prediction History

![CropYield prediction history](docs/screenshots/prediction-history.png)

## Documentation

- [System Architecture](docs/ARCHITECTURE.md) — application components, startup behavior, model runtime, and deployment considerations.
- [User Guide](docs/USER_GUIDE.md) — account setup, prediction workflow, scenario comparison, and prediction history.
- [API Documentation](docs/API_DOCUMENTATION.md) — API endpoints, authentication, request/response formats, and error handling.

## Running Tests

With the virtual environment activated and the FastAPI dependencies installed, run:

```bash
python -m pytest tests/test_api.py -q
```

The API test suite covers model health, frontend serving, metadata, prediction responses, crop-ranking benchmarks, invalid inputs, account verification, session behavior, and prediction history.

## Model Interpretation

CropYield Predictor combines machine-learning inference with a crop-specific historical comparison to make its results more informative:

- **Learned predictions:** The LightGBM model applies patterns learned from its training data to the selected region and growing conditions, generating a yield estimate for each supported crop.
- **Context-aware comparison:** Each prediction is evaluated against the historical mean for the same crop in the same region. This provides context that a raw yield figure alone cannot provide.
- **Relative suitability:** The ranking highlights crops with the greatest predicted improvement over their own regional baselines, helping users explore which crops may respond most favorably to the selected conditions.
- **Scenario exploration:** Users can change one or more conditions and compare how the model's estimates and crop rankings respond across scenarios.

The model's historical reference data currently extends through 2017. Predictions are model-generated estimates based on the patterns represented in the saved training data; they are intended to support agricultural exploration and comparison, not to replace field measurements or local agronomic judgment.
