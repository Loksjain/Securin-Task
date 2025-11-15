import argparse
import json
import logging
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from . import database

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
LOGGER = logging.getLogger("recipe_api")


def parse_numeric_filter(raw: Optional[str]) -> Optional[Tuple[str, float]]:
    if not raw:
        return None

    raw = raw.strip()
    operators = ["<=", ">=", "<", ">", "==", "="]
    operator = "="
    for op in operators:
        if raw.startswith(op):
            operator = "==" if op == "=" else op
            raw = raw[len(op) :].strip()
            break
    try:
        value = float(raw)
    except ValueError:
        return None

    if operator == "==":
        operator = "="
    return operator, value


def parse_pagination(query: Dict[str, Any], default_limit: int = 10) -> Tuple[int, int]:
    try:
        page = int(query.get("page", ["1"])[0])
    except ValueError:
        page = 1
    page = max(page, 1)

    try:
        limit = int(query.get("limit", [str(default_limit)])[0])
    except ValueError:
        limit = default_limit
    limit = max(1, min(limit, 100))

    offset = (page - 1) * limit
    return limit, offset


class RecipeRequestHandler(BaseHTTPRequestHandler):
    db_path: Path = Path("my_database.db")

    def log_message(self, format: str, *args: Any) -> None:
        LOGGER.info("%s - %s", self.client_address[0], format % args)

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/recipes":
            self.handle_list(parsed)
        elif parsed.path == "/api/recipes/search":
            self.handle_search(parsed)
        elif parsed.path == "/api/health":
            self._send_json({"status": "ok"})
        else:
            self.send_error(HTTPStatus.NOT_FOUND, "Endpoint not found")

    def handle_list(self, parsed) -> None:
        query = parse_qs(parsed.query)
        limit, offset = parse_pagination(query, default_limit=10)
        total, recipes = database.fetch_recipes(self.db_path, limit, offset)
        page = offset // limit + 1 if limit else 1
        response = {
            "page": page,
            "limit": limit,
            "total": total,
            "data": recipes,
        }
        self._send_json(response)

    def handle_search(self, parsed) -> None:
        query = parse_qs(parsed.query)
        numeric_filters: Dict[str, Tuple[str, float]] = {}
        textual_filters: Dict[str, str] = {}

        for key, column in (
            ("calories", "calories"),
            ("rating", "rating"),
            ("total_time", "total_time"),
            ("prep_time", "prep_time"),
            ("cook_time", "cook_time"),
        ):
            parsed_filter = parse_numeric_filter(query.get(key, [None])[0])
            if parsed_filter:
                numeric_filters[column] = parsed_filter

        for key, column in (("title", "title"), ("cuisine", "cuisine")):
            value = query.get(key, [None])[0]
            if value:
                textual_filters[column] = value

        limit, offset = parse_pagination(query, default_limit=10)
        total, recipes = database.search_recipes(
            self.db_path,
            numeric_filters,
            textual_filters,
            limit,
            offset,
        )
        page = offset // limit + 1 if limit else 1
        response = {
            "page": page,
            "limit": limit,
            "total": total,
            "data": recipes,
        }
        self._send_json(response)

    def _send_json(self, payload: Dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_server(
    host: str,
    port: int,
    db_path: Path,
) -> None:
    handler_class = type("RecipeHandler", (RecipeRequestHandler,), {"db_path": db_path})
    server = ThreadingHTTPServer((host, port), handler_class)
    LOGGER.info("Starting server on %s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Shutting down server...")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Recipe API backed by SQLite.")
    parser.add_argument("--db-path", type=Path, default=Path("my_database.db"), help="Path to the SQLite database.")
    parser.add_argument(
        "--json-path",
        type=Path,
        default=Path("Docs") / "US_recipes_null.json",
        help="Path to the source recipes JSON file.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host/IP to bind the HTTP server.")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind the HTTP server.")
    parser.add_argument(
        "--reload-data",
        action="store_true",
        help="Rebuild the recipes table from the JSON file before starting the server.",
    )
    args = parser.parse_args()

    database.initialize_database(args.db_path)
    if args.reload_data or not database.has_data(args.db_path):
        count = database.seed_database(args.db_path, args.json_path, replace=True)
        LOGGER.info("Loaded %s recipes into %s", count, args.db_path)
    else:
        LOGGER.info("Database already populated, skipping data load.")

    run_server(args.host, args.port, args.db_path)


if __name__ == "__main__":
    main()
