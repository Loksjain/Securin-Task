from pathlib import Path

from backend import database


def main() -> None:
    db_path = Path("my_database.db")
    json_path = Path("Docs") / "US_recipes_null.json"
    database.initialize_database(db_path)
    count = database.seed_database(db_path, json_path, replace=True)
    print(f"Loaded {count} recipes into {db_path}")


if __name__ == "__main__":
    main()
