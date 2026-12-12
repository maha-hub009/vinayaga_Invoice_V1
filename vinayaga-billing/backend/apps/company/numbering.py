def format_number(prefix: str, fy_label: str, number: int, padding: int) -> str:
    """e.g. INV/2026-27/0001. Empty parts are skipped. Phase 4 uses this for real invoices."""
    parts = [prefix.strip(), fy_label.strip(), str(number).zfill(padding)]
    return "/".join(p for p in parts if p)
