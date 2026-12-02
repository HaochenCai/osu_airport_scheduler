"""Local input UI for the operations ILP.

Run from this directory:

    .venv/bin/python ui_server.py
"""

from __future__ import annotations

import datetime as dt
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from openpyxl import load_workbook

from excel_io import (
    INPUT_COLUMNS,
    model_data_from_workbook,
    workbook_from_tables,
    write_add_user_input,
    write_airport_input,
    write_clear_weather_input,
    write_demo_input,
    write_smoke_input,
)
from model import solve


ROOT = Path(__file__).resolve().parent
UI_ROOT = ROOT / "ui"
EXAMPLE_WRITERS = {
    "small": write_smoke_input,
    "add-user": write_add_user_input,
    "clear-weather": write_clear_weather_input,
    "full-week": write_demo_input,
    "airport": write_airport_input,
}
HOST = "127.0.0.1"
PORT = 8765

CONFIG_KEYS = (
    "slot_minutes",
    "default_omega",
    "default_mu",
    "demand_mode",
    "time_limit_seconds",
    "solver_name",
)


def _cell_json(value):
    if value is None:
        return ""
    if isinstance(value, dt.datetime):
        return f"{value.hour:02d}:{value.minute:02d}"
    if isinstance(value, dt.time):
        return f"{value.hour:02d}:{value.minute:02d}"
    if isinstance(value, bool):
        return 1 if value else 0
    return value


def example_payload(name: str) -> dict:
    path = ROOT / "data" / f"example_{name}.xlsx"
    EXAMPLE_WRITERS[name](path)
    wb = load_workbook(path, data_only=True)
    payload = {"config": {}}
    for name, columns in INPUT_COLUMNS.items():
        rows = []
        if name in wb.sheetnames:
            headers = {}
            for cell in wb[name][1]:
                key = "" if cell.value is None else str(cell.value).strip()
                if key:
                    headers[key] = cell.column
            for excel_row in wb[name].iter_rows(min_row=2, values_only=False):
                record = {
                    column: _cell_json(wb[name].cell(excel_row[0].row, col).value)
                    for column, col in headers.items()
                    if column in columns
                }
                if not any(str(value).strip() for value in record.values()):
                    continue
                rows.append(record)
        if name == "config":
            payload["config"] = {row.get("key"): row.get("value") for row in rows if row.get("key")}
        else:
            payload[name] = rows
    for key in CONFIG_KEYS:
        payload["config"].setdefault(key, "")
    return payload


def _config_table(config: dict) -> list:
    return [{"key": key, "value": config.get(key, ""), "note": ""} for key in CONFIG_KEYS]


def solve_payload(payload: dict) -> dict:
    tables = {"config": _config_table(payload.get("config") or {})}
    for name in INPUT_COLUMNS:
        if name == "config":
            continue
        tables[name] = payload.get(name) or []
    data = model_data_from_workbook(workbook_from_tables(tables))
    result = solve(data)
    return {
        "status": result.status,
        "objective": result.objective,
        "n_assignments": len(result.assignments),
        "n_variables": result.n_variables,
        "n_constraints": result.n_constraints,
        "notes": data.notes,
        "slots": [
            {"day_id": slot.day_id, "start": slot.start_label, "end": slot.end_label}
            for slot in data.slots
        ],
        "resources": {
            "aircraft": [{"id": aid, "name": data.aircraft_type.get(aid, "")} for aid in data.aircraft],
            "instructors": [{"id": iid, "name": data.instructor_name.get(iid, "")} for iid in data.instructors],
            "simulators": [{"id": sid, "name": data.simulator_name.get(sid, "")} for sid in data.simulators],
            "users": [{"id": uid, "name": data.user_name.get(uid, "")} for uid in data.users],
        },
        "schedule": result.assignments,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        print(f"{self.address_string()} {fmt % args}")

    def _send(self, status: int, body, content_type: str) -> None:
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    def _send_json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/example":
            name = parse_qs(parsed.query).get("name", ["small"])[0]
            if name not in EXAMPLE_WRITERS:
                self._send_json(404, {"error": "Unknown example."})
                return
            try:
                self._send_json(200, example_payload(name))
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return
        if path == "/":
            path = "/index.html"
        file_path = (UI_ROOT / path.lstrip("/")).resolve()
        try:
            file_path.relative_to(UI_ROOT.resolve())
        except ValueError:
            self._send(404, "Not found", "text/plain; charset=utf-8")
            return
        if not file_path.is_file():
            self._send(404, "Not found", "text/plain; charset=utf-8")
            return
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
        }.get(file_path.suffix, "application/octet-stream")
        self._send(200, file_path.read_bytes(), content_type)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/solve":
            self._send_json(404, {"error": "Not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            self._send_json(200, solve_payload(payload))
        except Exception as exc:
            self._send_json(400, {"error": str(exc)})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Open http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
