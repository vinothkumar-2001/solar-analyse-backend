# Solar Site Analyzer — Backend

Django REST Framework API and spatial-scoring engine for the Solar Site Analyzer application.

## Features

- 50-site CSV import with an idempotent management command
- SQLite database by default
- Optional MySQL database support
- Five-factor solar suitability scoring
- Custom scoring-weight recalculation
- Site filtering, sorting, and pagination
- Top-10 site rankings
- Statistical aggregates and category breakdowns
- CSV and JSON export
- CORS support for Angular development

## Technology

- Python 3.10 or newer recommended
- Django 5
- Django REST Framework
- django-cors-headers
- SQLite by default
- MySQL optional

## Prerequisites

Install:

- Python 3.10 or newer
- pip
- Virtual environment support
- Node.js and Angular are only required for the frontend
- MySQL is optional

Verify Python:

```powershell
python --version
pip --version
```

## Setup and Installation

Open a terminal in this `backend` directory:

```powershell
cd "C:\Users\vinot\Downloads\Assessment - Solar-site-analyzer\solar-site-analyzer\backend"
```

Create a virtual environment:

```powershell
python -m venv venv
```

Activate it on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use Command Prompt:

```cmd
venv\Scripts\activate.bat
```

Install Python dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Database Setup

### SQLite (default)

No database server setup is required. The database file is:

```text
backend/db.sqlite3
```

Apply migrations:

```powershell
python manage.py migrate
```

Import all candidate sites:

```powershell
python manage.py import_csv
```

To replace existing imported site data before re-importing:

```powershell
python manage.py import_csv --clear
```

To import a different CSV file:

```powershell
python manage.py import_csv --csv "C:\full\path\to\file.csv"
```

### Optional MySQL Setup

Create the database and a backend user, then set environment variables before starting Django:

```powershell
$env:DB_ENGINE="mysql"
$env:DB_NAME="solar_site_analyzer"
$env:DB_USER="root"
$env:DB_PASSWORD="your_password"
$env:DB_HOST="localhost"
$env:DB_PORT="3306"

python manage.py migrate
python manage.py import_csv
```

For Command Prompt:

```cmd
set DB_ENGINE=mysql
set DB_NAME=solar_site_analyzer
set DB_USER=root
set DB_PASSWORD=your_password
set DB_HOST=localhost
set DB_PORT=3306

python manage.py migrate
python manage.py import_csv
```

A complete MySQL SQL schema is available at:

```text
../database_schema.sql
```

## Run the Development Server

With the virtual environment activated:

```powershell
cd "C:\Users\vinot\Downloads\Assessment - Solar-site-analyzer\solar-site-analyzer\backend"
python manage.py runserver 127.0.0.1:8000
```

Backend URL:

```text
http://localhost:8000
```

API base URL:

```text
http://localhost:8000/api
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/sites/` | List sites with filters and pagination |
| GET | `/api/sites/top10/` | Return ten highest-scored sites |
| GET | `/api/sites/<site_id>/` | Return site details and score breakdown |
| POST | `/api/analyze/` | Recalculate scores using custom weights |
| GET | `/api/statistics/` | Return portfolio statistics |
| GET | `/api/export/?format=csv` | Export filtered site data as CSV |
| GET | `/api/export/?format=json` | Export filtered site data as JSON |
| GET | `/api/parameters/` | Read scoring parameters |
| PUT | `/api/parameters/` | Update scoring parameters |

Site-list query parameters:

```text
min_score, max_score, land_type, region, sort_by, limit, offset
```

Example:

```text
http://localhost:8000/api/sites/?min_score=80&land_type=Open+Land&sort_by=-score&limit=10&offset=0
```

## Custom Weight Request

```json
POST /api/analyze/

{
  "weights": {
    "solar": 0.35,
    "area": 0.25,
    "grid": 0.20,
    "slope": 0.15,
    "infrastructure": 0.05
  }
}
```

The five weights must be numeric and sum to `1.00`.

## Scoring Formula

```text
Total Suitability =
  solar_score * 0.35
  + area_score * 0.25
  + grid_score * 0.20
  + slope_score * 0.15
  + infrastructure_score * 0.05
```

The application normalizes each raw factor to a 0–100 component score before applying weights.

## Project Structure

```text
backend/
├── manage.py
├── requirements.txt
├── db.sqlite3
├── solar_backend/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── sites/
    ├── models.py
    ├── scoring.py
    ├── serializers.py
    ├── views.py
    ├── urls.py
    ├── tests.py
    └── management/commands/import_csv.py
```

## Testing

Run the complete Django test suite:

```powershell
python manage.py test
```

Run tests for the sites application:

```powershell
python manage.py test sites
```

Create Django superuser for the admin panel:

```powershell
python manage.py createsuperuser
```

Admin URL:

```text
http://localhost:8000/admin/
```

## Useful Django Commands

```powershell
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py showmigrations
python manage.py shell
```

## Troubleshooting

### `ModuleNotFoundError: No module named django`

The virtual environment is not active or dependencies are not installed:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### `CSV file not found`

Run the command from `backend` or pass an explicit path:

```powershell
python manage.py import_csv --csv "C:\Users\vinot\Downloads\Assessment - Solar-site-analyzer\solar-site-analyzer\solar_sites_data.csv"
```

### Port 8000 is already occupied

```powershell
python manage.py runserver 127.0.0.1:8001
```

Update the frontend API URL to use port `8001`.

### Angular receives CORS errors

Django is configured to allow all origins for local development. Confirm `corsheaders` is installed and `CorsMiddleware` appears in `solar_backend/settings.py`.

### Reset the local database

Stop the server, delete `backend/db.sqlite3`, then run:

```powershell
python manage.py migrate
python manage.py import_csv
```

Do not delete `db.sqlite3` if existing site data must be preserved.
