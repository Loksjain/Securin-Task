# Securein Task - Recipe Data Collection and API

This project parses the provided `US_recipes_null.json` dataset, stores normalised recipe records in SQLite, exposes a REST API for accessing the data, and delivers a React frontend for browsing, filtering, and inspecting recipes.

## Project Layout

- `backend/` - Python backend (data ingestion, SQLite helpers, HTTP API).
- `frontend/` - React + Vite application that consumes the REST API.
- `schema.sql` - Database schema and supporting indexes.
- `Docs/US_recipes_null.json` - Source dataset.
- `my_database.db` - SQLite database generated after seeding.

## Prerequisites

- Python 3.8+ available via the `py -3` launcher (the Windows default).
- Node.js 18+ (for the React frontend).
- No third-party Python libraries are required; only packages defined in `frontend/package.json` are used for the UI.

## 1. Database Setup & Seeding

The seeding routine reads the JSON file, cleans numeric fields (treating `NaN`/`NA`/`null` as `NULL`), serialises the original nutrient payload, and saves additional helper values (calories and serves count) to simplify querying.

Run once to create or refresh the database:

```powershell
py -3 -m backend.app --reload-data
```

Useful options:

- `--db-path` - Custom database location (defaults to `my_database.db`).
- `--json-path` - Alternate dataset path (defaults to `Docs/US_recipes_null.json`).
- `--reload-data` - Forces a full refresh from the JSON file. Without it the loader only runs when the table is empty.

The same ingestion logic is exposed via `backend/database.py::seed_database` should you want to script the process separately.

## 2. Running the API Server

The command above both seeds the dataset and starts the HTTP server:

```powershell
py -3 -m backend.app --host 127.0.0.1 --port 8000
```

Endpoints:

### `GET /api/recipes`
Fetch paginated recipes sorted by rating (descending).

Query parameters:
- `page` - 1-based page index (default `1`).
- `limit` - Page size (default `10`, capped at `100`).

Example:
```bash
curl "http://127.0.0.1:8000/api/recipes?page=1&limit=10"
```

### `GET /api/recipes/search`
Filter recipes by numeric or textual criteria. Supports pagination identical to the main endpoint.

Query parameters:
- `title` - Partial match on recipe title (case-insensitive).
- `cuisine` - Partial match on cuisine.
- `rating` - Numeric filter (`<`, `<=`, `=`, `>=`, `>`). Example: `rating=>=4.5`.
- `total_time`, `prep_time`, `cook_time` - Numeric filters, same format as `rating`.
- `calories` - Numeric filter using the parsed calorie value.

Example:
```bash
curl "http://127.0.0.1:8000/api/recipes/search?title=pie&rating=>=4.5&calories=<=400&limit=5"
```

Responses share the same shape:

```json
{
  "page": 1,
  "limit": 10,
  "total": 8244,
  "data": [
    {
      "id": 1,
      "source_id": "0",
      "title": "Sweet Potato Pie",
      "cuisine": "Southern Recipes",
      "rating": 4.8,
      "prep_time": 15,
      "cook_time": 100,
      "total_time": 115,
      "description": "...",
      "nutrients": {
        "calories": "389 kcal",
        "carbohydrateContent": "48 g"
      },
      "calories": 389.0,
      "serves": "8 servings",
      "serves_count": 8,
      "url": "https://www.allrecipes.com/recipe/12142/sweet-potato-pie-i/",
      "ingredients": ["..."],
      "instructions": ["..."]
    }
  ]
}
```

## 3. Frontend Usage

1. Start the API server as described above.
2. Run the React dev server:
   ```powershell
   cd frontend
   npm install    # first run only
   npm run dev
   ```
3. Open the URL printed by Vite (defaults to http://localhost:5173).

Environment overrides:
- Create a `.env` file inside `frontend/` and set `VITE_API_BASE` to point at a different backend (defaults to `http://127.0.0.1:8000/api`).

Features:
- Paginated table with adjustable page size (15, 25, 50 rows).
- Column-level filters for Title, Cuisine, Rating, Total Time.
- Calorie filter (operator + value) that sends requests through the search endpoint.
- Ratings rendered as stars with numeric values.
- Row click (or Enter/Space) opens a right-side detail drawer showing description, time breakdown, and nutrition table.
- Graceful fallback messaging when no results match the filters or when the API is unreachable.

## 4. Database Schema Reference

The database is created automatically, but `schema.sql` mirrors the structure:

```sql
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT UNIQUE,
    title TEXT,
    cuisine TEXT,
    rating REAL,
    prep_time INTEGER,
    cook_time INTEGER,
    total_time INTEGER,
    description TEXT,
    nutrients TEXT,
    calories REAL,
    serves TEXT,
    serves_count INTEGER,
    url TEXT,
    ingredients TEXT,
    instructions TEXT
);
```

Indexes cover rating, cuisine, title, total time, and calories to keep search queries responsive.

## 5. Testing & Troubleshooting

- Quickly validate the ingestion:
  ```powershell
  py -3 -c "from pathlib import Path; from backend import database; print(database.has_data(Path('my_database.db')))"
  ```
- Health-check endpoint: `http://127.0.0.1:8000/api/health`.
- If the frontend shows "Unable to load recipes. Please ensure the API server is running.", confirm the backend is running and the port matches `VITE_API_BASE`.

## 6. Next Steps (Optional Enhancements)

1. Add POST/PUT endpoints to allow recipe editing or user-submitted entries.
2. Expand search filters (for example, ingredients or serves count) and surface them in the UI.
3. Ship a Dockerfile or scripts to package backend and frontend together.



