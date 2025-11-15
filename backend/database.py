import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA = """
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
"""

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_recipes_rating ON recipes(rating);",
    "CREATE INDEX IF NOT EXISTS idx_recipes_cuisine ON recipes(cuisine);",
    "CREATE INDEX IF NOT EXISTS idx_recipes_title ON recipes(title);",
    "CREATE INDEX IF NOT EXISTS idx_recipes_total_time ON recipes(total_time);",
    "CREATE INDEX IF NOT EXISTS idx_recipes_calories ON recipes(calories);",
]

NUMERIC_SENTINELS = {"na", "nan", "null", "", "none"}


def initialize_database(db_path: Path) -> None:
    """Create the recipes table and supporting indexes if they do not exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA)
        for ddl in INDEXES:
            conn.execute(ddl)
        conn.commit()


def clean_number(value: Any) -> Optional[float]:
    """Convert various representations of numbers to float, falling back to None."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (value != value):
            return None
        return float(value)
    if isinstance(value, str):
        trimmed = value.strip()
        if trimmed.lower() in NUMERIC_SENTINELS:
            return None
        try:
            return float(trimmed)
        except ValueError:
            number = ""
            decimal_seen = False
            for ch in trimmed:
                if ch.isdigit():
                    number += ch
                elif ch == "." and not decimal_seen:
                    number += ch
                    decimal_seen = True
                elif number:
                    break
            if number:
                try:
                    return float(number)
                except ValueError:
                    return None
    return None


def clean_serves(serves_value: Any) -> Tuple[Optional[str], Optional[int]]:
    if serves_value is None:
        return None, None
    if isinstance(serves_value, (int, float)):
        return str(serves_value), int(serves_value)
    if isinstance(serves_value, str):
        text = serves_value.strip()
        number = ""
        for ch in text:
            if ch.isdigit():
                number += ch
            elif number:
                break
        return text or None, int(number) if number else None
    return None, None


def load_recipes(json_path: Path) -> Iterable[Tuple[str, Dict[str, Any]]]:
    """Yield recipe entries from the JSON file as (source_id, data) tuples."""
    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    for source_id, raw in data.items():
        if not isinstance(raw, dict):
            continue
        title = raw.get("title")
        if not title:
            continue
        yield source_id, raw


def transform_recipe(source_id: str, raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise a raw recipe dictionary into the schema we store."""
    nutrients_raw = raw.get("nutrients") or {}
    nutrients_serialised = json.dumps(nutrients_raw, ensure_ascii=False)
    calories_value = clean_number(nutrients_raw.get("calories"))
    serves_text, serves_count = clean_serves(raw.get("serves"))

    return {
        "source_id": source_id,
        "title": raw.get("title"),
        "cuisine": raw.get("cuisine"),
        "rating": clean_number(raw.get("rating")),
        "prep_time": clean_number(raw.get("prep_time")),
        "cook_time": clean_number(raw.get("cook_time")),
        "total_time": clean_number(raw.get("total_time")),
        "description": raw.get("description"),
        "nutrients": nutrients_serialised,
        "calories": calories_value,
        "serves": serves_text,
        "serves_count": serves_count,
        "url": raw.get("URL"),
        "ingredients": json.dumps(raw.get("ingredients") or [], ensure_ascii=False),
        "instructions": json.dumps(raw.get("instructions") or [], ensure_ascii=False),
    }


def seed_database(db_path: Path, json_path: Path, replace: bool = False) -> int:
    """
    Populate the database with recipes from the JSON file.

    Args:
        db_path: Path to the SQLite database file.
        json_path: Path to the JSON dataset.
        replace: If True, existing entries for the same source_id will be replaced.

    Returns:
        Number of recipes inserted or updated.
    """
    initialize_database(db_path)
    entries = [transform_recipe(source_id, raw) for source_id, raw in load_recipes(json_path)]
    if not entries:
        return 0

    placeholders = ", ".join(f":{key}" for key in entries[0].keys())
    columns = ", ".join(entries[0].keys())
    if replace:
        sql = f"INSERT OR REPLACE INTO recipes ({columns}) VALUES ({placeholders});"
    else:
        sql = (
            f"INSERT INTO recipes ({columns}) VALUES ({placeholders}) "
            "ON CONFLICT(source_id) DO UPDATE SET "
            + ", ".join(f"{col}=excluded.{col}" for col in entries[0].keys() if col != "source_id")
            + ";"
        )

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executemany(sql, entries)
        conn.commit()
    return len(entries)


def fetch_recipes(
    db_path: Path,
    limit: int,
    offset: int,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Fetch recipes ordered by rating descending along with total count."""
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        total_row = conn.execute("SELECT COUNT(*) AS count FROM recipes;").fetchone()
        rows = conn.execute(
            """
            SELECT *
            FROM recipes
            ORDER BY rating IS NULL, rating DESC
            LIMIT ? OFFSET ?;
            """,
            (limit, offset),
        ).fetchall()
    return total_row["count"], [_row_to_recipe(row) for row in rows]


def search_recipes(
    db_path: Path,
    filters: Dict[str, Tuple[str, Any]],
    partial_filters: Dict[str, str],
    limit: int,
    offset: int,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Search recipes with numeric and text filters."""
    where_clauses: List[str] = []
    params: List[Any] = []

    for column, (operator, value) in filters.items():
        where_clauses.append(f"{column} {operator} ?")
        params.append(value)

    for column, value in partial_filters.items():
        where_clauses.append(f"LOWER({column}) LIKE ?")
        params.append(f"%{value.lower()}%")

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

    query = f"""
        SELECT *
        FROM recipes
        {where_sql}
        ORDER BY rating IS NULL, rating DESC
        LIMIT ? OFFSET ?;
    """
    count_query = f"SELECT COUNT(*) AS count FROM recipes {where_sql};"

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        total_row = conn.execute(count_query, params).fetchone()
        rows = conn.execute(query, params + [limit, offset]).fetchall()

    return total_row["count"], [_row_to_recipe(row) for row in rows]


def _row_to_recipe(row: sqlite3.Row) -> Dict[str, Any]:
    nutrients = json.loads(row["nutrients"]) if row["nutrients"] else {}
    ingredients = json.loads(row["ingredients"]) if row["ingredients"] else []
    instructions = json.loads(row["instructions"]) if row["instructions"] else []
    return {
        "id": row["id"],
        "source_id": row["source_id"],
        "title": row["title"],
        "cuisine": row["cuisine"],
        "rating": row["rating"],
        "prep_time": row["prep_time"],
        "cook_time": row["cook_time"],
        "total_time": row["total_time"],
        "description": row["description"],
        "nutrients": nutrients,
        "calories": row["calories"],
        "serves": row["serves"],
        "serves_count": row["serves_count"],
        "url": row["url"],
        "ingredients": ingredients,
        "instructions": instructions,
    }


def has_data(db_path: Path) -> bool:
    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT EXISTS(SELECT 1 FROM recipes LIMIT 1);").fetchone()
    return bool(row[0]) if row else False
