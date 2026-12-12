import csv
import io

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


def read_rows(upload):
    """Returns [(line_number, {column: text})]. Raises CsvError for file-level problems."""
    if upload.size > MAX_BYTES:
        raise CsvError("The file is larger than 2 MB.")
    try:
        text = upload.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvError("The file must be UTF-8 CSV. In Excel, save as 'CSV UTF-8'.")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise CsvError("The file is empty.")
    headers = [(h or "").strip().lower() for h in reader.fieldnames]
    reader.fieldnames = headers
    missing = [c for c in REQUIRED if c not in headers]
    if missing:
        raise CsvError(f"Missing required column(s): {', '.join(missing)}.")
    unknown = [h for h in headers if h not in COLUMNS]
    if unknown:
        raise CsvError(f"Unknown column(s): {', '.join(unknown)}. Use the template's columns.")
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


def flatten_errors(errors):
    parts = []
    for field, msgs in errors.items():
        msgs = msgs if isinstance(msgs, (list, tuple)) else [msgs]
        parts.append(f"{field}: {' '.join(str(m) for m in msgs)}")
    return "; ".join(parts)
