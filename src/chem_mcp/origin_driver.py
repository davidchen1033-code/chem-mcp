"""Origin COM automation helpers."""

from __future__ import annotations

import platform
import csv
from pathlib import Path
from typing import Any


try:
    import win32com.client
except ImportError:  # pragma: no cover - import availability varies by host
    win32com = None  # type: ignore[assignment]


ORIGIN_PROG_IDS = [
    "Origin.ApplicationSI",
    "Origin.ApplicationCOMSI",
    "Origin.Application",
]

SUPPORTED_IMPORT_FORMATS = {
    "auto",
    "csv",
    "xlsx",
    "txt",
    "dat",
}


class OriginError(RuntimeError):
    """Raised when Origin-specific operations fail."""

    def __init__(self, code: str, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def detect_origin() -> dict[str, Any]:
    """Detect whether Origin automation is available on this machine."""
    if platform.system() != "Windows":
        return {
            "ok": True,
            "backend": "origin",
            "installed": False,
            "version": None,
            "driver": None,
            "workspace_available": False,
            "warnings": ["Origin automation is only supported on Windows."],
        }

    if win32com is None:
        return {
            "ok": True,
            "backend": "origin",
            "installed": False,
            "version": None,
            "driver": None,
            "workspace_available": False,
            "warnings": ["pywin32 is not installed, so Origin COM automation is unavailable."],
        }

    last_error: str | None = None
    for prog_id in ORIGIN_PROG_IDS:
        try:
            with _origin_app(prog_id=prog_id, visible=False) as app:
                return {
                    "ok": True,
                    "backend": "origin",
                    "installed": True,
                    "version": _detect_origin_version(),
                    "driver": "com",
                    "prog_id": prog_id,
                    "workspace_available": True,
                    "warnings": [],
                }
        except OriginError as exc:
            last_error = exc.message

    return {
        "ok": True,
        "backend": "origin",
        "installed": False,
        "version": None,
        "driver": None,
        "workspace_available": False,
        "warnings": [last_error or "Origin COM automation could not be started."],
    }


def import_file(
    input_path: str,
    *,
    project_name: str | None = None,
    worksheet_name: str | None = None,
    format_hint: str = "auto",
) -> dict[str, Any]:
    """Import a data file into Origin using the COM automation server."""
    normalized_path = Path(input_path).expanduser()
    if not normalized_path.exists():
        raise OriginError(
            "INPUT_NOT_FOUND",
            f"Input file was not found: {normalized_path}",
            details={"input_path": str(normalized_path)},
        )

    if not normalized_path.is_file():
        raise OriginError(
            "INPUT_NOT_FILE",
            f"Input path is not a file: {normalized_path}",
            details={"input_path": str(normalized_path)},
        )

    hint = format_hint.lower().strip() if format_hint else "auto"
    if hint not in SUPPORTED_IMPORT_FORMATS:
        raise OriginError(
            "UNSUPPORTED_FORMAT_HINT",
            f"Unsupported format_hint '{format_hint}'.",
            details={"format_hint": format_hint, "supported": sorted(SUPPORTED_IMPORT_FORMATS)},
        )

    importer = _choose_importer(normalized_path, hint)
    resolved_book_name = _sanitize_page_name(project_name or normalized_path.stem)
    resolved_worksheet_name = _sanitize_sheet_name(worksheet_name or "Sheet1")

    with _origin_app(visible=False) as app:
        escaped_input = _lt_quote(str(normalized_path.resolve()))

        if resolved_book_name:
            app.Execute(f"newbook name:=\"{resolved_book_name}\" result:=bk;")
        else:
            app.Execute("newbook result:=bk;")

        app.Execute(f'fname$="{escaped_input}";')
        if not app.Execute(importer):
            raise OriginError(
                "IMPORT_FAILED",
                f"Origin import command failed for {normalized_path.name}.",
                details={"input_path": str(normalized_path), "importer": importer},
            )

        worksheet = _safe_active_worksheet(app)
        if worksheet is None:
            raise OriginError(
                "WORKSHEET_NOT_FOUND",
                "Origin did not expose an active worksheet after import.",
            )

        _rename_active_book_and_sheet(
            app,
            worksheet,
            book_name=resolved_book_name,
            sheet_name=resolved_worksheet_name,
        )

        book_name = _safe_ltstr(app, "page.name$")
        active_sheet_name = _safe_str_attr(worksheet, "Name") or resolved_worksheet_name
        rows = _safe_used_rows(app)
        cols = _safe_used_cols(app)

        return {
            "ok": True,
            "backend": "origin",
            "input_path": str(normalized_path.resolve()),
            "project_name": book_name or resolved_book_name,
            "book_name": book_name or resolved_book_name,
            "worksheet_name": active_sheet_name,
            "format_hint": hint,
            "resolved_importer": importer,
            "rows_imported": rows,
            "data_rows_imported": _estimate_data_rows(normalized_path, hint, rows),
            "columns_imported": cols,
            "warnings": [],
        }


class _OriginAppSession:
    """Small context manager around an Origin COM application instance."""

    def __init__(self, *, prog_id: str = "Origin.ApplicationSI", visible: bool = False) -> None:
        self.prog_id = prog_id
        self.visible = visible
        self._app = None

    def __enter__(self) -> Any:
        if win32com is None:
            raise OriginError("PYWIN32_MISSING", "pywin32 is required for Origin COM automation.")
        try:
            self._app = win32com.client.DispatchEx(self.prog_id)
        except Exception as exc:  # pragma: no cover - host-specific COM failure
            raise OriginError(
                "ORIGIN_COM_UNAVAILABLE",
                f"Could not start Origin COM server '{self.prog_id}'.",
                details={"prog_id": self.prog_id, "error": str(exc)},
            ) from exc

        try:
            try:
                self._app.Visible = self.visible
            except Exception:
                pass
            return self._app
        except Exception:
            self._close()
            raise

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._close()

    def _close(self) -> None:
        if self._app is None:
            return
        try:
            self._app.Exit()
        except Exception:
            pass
        self._app = None


def _origin_app(*, prog_id: str = "Origin.ApplicationSI", visible: bool = False) -> _OriginAppSession:
    return _OriginAppSession(prog_id=prog_id, visible=visible)


def _choose_importer(input_path: Path, format_hint: str) -> str:
    suffix = input_path.suffix.lower()
    effective = format_hint
    if effective == "auto":
        if suffix == ".csv":
            effective = "csv"
        elif suffix in {".txt", ".dat"}:
            effective = "txt"
        elif suffix in {".xls", ".xlsx"}:
            effective = "xlsx"
        else:
            effective = "txt"

    if effective == "csv":
        return "impCSV fname:=fname$;"
    if effective == "xlsx":
        return "impExcel fname:=fname$;"
    if effective in {"txt", "dat"}:
        return "impASC fname:=fname$;"

    raise OriginError(
        "UNSUPPORTED_IMPORTER",
        f"Could not map format_hint '{format_hint}' to an Origin importer.",
        details={"input_path": str(input_path), "format_hint": format_hint},
    )


def _sanitize_page_name(value: str) -> str:
    cleaned = "".join(ch for ch in value if ch.isalnum() or ch == "_")
    return cleaned[:21] or "Book1"


def _sanitize_sheet_name(value: str) -> str:
    cleaned = "".join(ch for ch in value if ch not in {"[", "]", ","})
    cleaned = cleaned.strip()
    return cleaned[:31] or "Sheet1"


def _lt_quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _safe_str_attr(obj: Any, name: str) -> str | None:
    try:
        value = getattr(obj, name)
    except Exception:
        return None
    if value is None:
        return None
    try:
        return str(value)
    except Exception:
        return None


def _safe_numeric_attr(obj: Any, name: str) -> int | None:
    try:
        value = getattr(obj, name)
    except Exception:
        return None
    try:
        return int(value)
    except Exception:
        return None


def _safe_ltstr(app: Any, expr: str) -> str | None:
    try:
        value = app.LTStr(expr)
    except Exception:
        return None
    if value is None:
        return None
    result = str(value).strip()
    return result or None


def _safe_active_worksheet(app: Any) -> Any | None:
    try:
        return app.FindWorksheet("")
    except Exception:
        return None


def _rename_active_book_and_sheet(app: Any, worksheet: Any, *, book_name: str, sheet_name: str) -> None:
    try:
        parent = worksheet.Parent
        parent.Name = book_name
    except Exception:
        try:
            current_name = _safe_ltstr(app, "page.name$")
            if current_name:
                app.Execute(f"win -r {current_name} {_lt_identifier(book_name)};")
        except Exception:
            pass
    try:
        worksheet.Name = sheet_name
    except Exception:
        try:
            app.Execute(f'wks.name$="{_lt_quote(sheet_name)}";')
        except Exception:
            pass


def _safe_used_rows(app: Any) -> int | None:
    return _safe_ltvar_int(app, "wks.maxRows")


def _safe_used_cols(app: Any) -> int | None:
    return _safe_ltvar_int(app, "wks.maxCols")


def _safe_ltvar_int(app: Any, expr: str) -> int | None:
    try:
        value = app.LTVar(expr)
    except Exception:
        return None
    try:
        return int(value)
    except Exception:
        return None


def _lt_identifier(value: str) -> str:
    cleaned = "".join(ch for ch in value if ch.isalnum() or ch == "_")
    return cleaned or "Book1"


def _detect_origin_version() -> str | None:
    """Try to infer the installed Origin version from the executable metadata."""
    candidates = [
        Path("C:/Program Files/OriginLab"),
        Path("C:/Program Files (x86)/OriginLab"),
    ]
    newest: Path | None = None
    for base in candidates:
        if not base.exists():
            continue
        matches = sorted(base.rglob("Origin*.exe"))
        if matches:
            newest = matches[-1]
            break

    if newest is None:
        return None

    try:
        from win32api import GetFileVersionInfo, LOWORD, HIWORD

        info = GetFileVersionInfo(str(newest), "\\")
        ms = info["FileVersionMS"]
        ls = info["FileVersionLS"]
        return ".".join(
            str(part)
            for part in (HIWORD(ms), LOWORD(ms), HIWORD(ls), LOWORD(ls))
        )
    except Exception:
        return newest.parent.name or newest.stem


def _estimate_data_rows(input_path: Path, format_hint: str, used_rows: int | None) -> int | None:
    """Best-effort estimate of data rows, excluding a header row when obvious."""
    if used_rows is None or used_rows <= 0:
        return used_rows

    effective = format_hint
    if effective == "auto":
        if input_path.suffix.lower() == ".csv":
            effective = "csv"
        elif input_path.suffix.lower() in {".txt", ".dat"}:
            effective = "txt"
        else:
            return used_rows

    if effective == "csv":
        try:
            with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.reader(handle))
        except UnicodeDecodeError:
            with input_path.open("r", encoding="gbk", newline="") as handle:
                rows = list(csv.reader(handle))
        if not rows:
            return 0
        first_row = rows[0]
        has_header = any(not _looks_numeric(cell) for cell in first_row if cell.strip())
        if has_header and used_rows > 0:
            return max(used_rows - 1, 0)
        return used_rows

    return used_rows


def _looks_numeric(value: str) -> bool:
    try:
        float(value)
        return True
    except ValueError:
        return False
