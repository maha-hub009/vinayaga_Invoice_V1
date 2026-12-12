import csv
import io
from decimal import Decimal
from zipfile import BadZipFile

import openpyxl

COLUMNS = ["name", "item_code", "description", "unit", "selling_price", "gst_rate", "hsn_sac", "status"]
REQUIRED = ["name", "selling_price", "gst_rate"]
MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000


class CsvError(Exception):
    pass


def safe_cell(value):
    """Stop spreadsheet formula injection when a CSV is opened in Excel."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def _validate_headers(raw_headers):
    if not raw_headers:
        raise CsvError("The file is empty.")
    headers = [(str(h) if h is not None else "").strip().lower() for h in raw_headers]
    if not any(headers):
        raise CsvError("The file is empty.")
    missing = [c for c in REQUIRED if c not in headers]
    if missing:
        raise CsvError(f"Missing required column(s): {', '.join(missing)}.")
    unknown = [h for h in headers if h and h not in COLUMNS]
    if unknown:
        raise CsvError(f"Unknown column(s): {', '.join(unknown)}. Use the template's columns.")
    return headers


def _cell_to_str(val, column_name):
    if val is None:
        return ""
    if isinstance(val, bool):
        return str(val).lower()
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        if column_name in ("hsn_sac", "item_code") and val.is_integer():
            return str(int(val))
        return format(Decimal(str(val)).normalize(), "f")
    return str(val).strip()


def _read_xlsx_rows(upload):
    try:
        wb = openpyxl.load_workbook(io.BytesIO(upload.read()), read_only=True, data_only=True)
    except (BadZipFile, OSError, ValueError):
        raise CsvError("Could not read the Excel file. Upload a valid .xlsx workbook or UTF-8 CSV.")

    try:
        ws = wb.active
        row_iter = ws.iter_rows(values_only=True)
        try:
            first_row = next(row_iter)
        except StopIteration:
            raise CsvError("The Excel sheet is empty.")

        headers = _validate_headers(first_row)
        rows = []
        for row_idx, values in enumerate(row_iter, start=2):
            clean = {}
            for col_idx, col_name in enumerate(headers):
                if not col_name:
                    continue
                raw_val = values[col_idx] if col_idx < len(values) else None
                clean[col_name] = _cell_to_str(raw_val, col_name)
            if not any(clean.values()):
                continue
            rows.append((row_idx, clean))
            if len(rows) > MAX_ROWS:
                raise CsvError(f"Too many rows (maximum {MAX_ROWS}).")
        if not rows:
            raise CsvError("The Excel sheet has no data rows.")
        return rows
    finally:
        wb.close()


def _read_csv_rows(upload):
    try:
        text = upload.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvError("The file must be UTF-8 CSV or an Excel (.xlsx) workbook.")
    reader = csv.DictReader(io.StringIO(text))
    headers = _validate_headers(reader.fieldnames)
    reader.fieldnames = headers
    rows = []
    for row in reader:
        clean = {k: (v or "").strip() for k, v in row.items() if k and isinstance(v, (str, type(None)))}
        if not any(clean.values()):
            continue
        rows.append((reader.line_num, clean))
        if len(rows) > MAX_ROWS:
            raise CsvError(f"Too many rows (maximum {MAX_ROWS}).")
    if not rows:
        raise CsvError("The file has no data rows.")
    return rows


def read_rows(upload):
    """Returns [(line_number, {column: text})] from either .xlsx or UTF-8 .csv."""
    if upload.size > MAX_BYTES:
        raise CsvError("The file is larger than 2 MB.")
    filename = (getattr(upload, "name", "") or "").lower()
    if filename.endswith(".xlsx"):
        return _read_xlsx_rows(upload)
    if filename.endswith(".xls"):
        raise CsvError("Legacy .xls files are not supported. Save as .xlsx or CSV UTF-8 and try again.")
    return _read_csv_rows(upload)


def flatten_errors(errors):
    parts = []
    for field, msgs in errors.items():
        msgs = msgs if isinstance(msgs, (list, tuple)) else [msgs]
        parts.append(f"{field}: {' '.join(str(m) for m in msgs)}")
    return "; ".join(parts)