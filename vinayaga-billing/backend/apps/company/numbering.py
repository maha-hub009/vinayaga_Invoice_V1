DEFAULT_NUMBER_TEMPLATE = "{PREFIX}/{FY}/{NUM}"


def format_number(
    prefix: str,
    fy_label: str,
    number: int,
    padding: int,
    template: str = DEFAULT_NUMBER_TEMPLATE,
) -> str:
    """Format an invoice number using a template with {PREFIX}, {FY}, and {NUM}.

    Supported tokens (case-insensitive): {PREFIX}, {FY}, {NUM}.
    Empty tokens (such as a blank fy_label) are omitted cleanly along with
    adjacent slashes or hyphens so there are never double separators.
    """
    clean_prefix = (prefix or "").strip()
    clean_fy = (fy_label or "").strip()
    clean_num = str(int(number)).zfill(max(1, int(padding or 1)))
    tpl = (template or DEFAULT_NUMBER_TEMPLATE).strip() or DEFAULT_NUMBER_TEMPLATE

    tokens = {
        "{PREFIX}": clean_prefix,
        "{FY}": clean_fy,
        "{NUM}": clean_num,
    }

    rendered = tpl
    for token, replacement in tokens.items():
        rendered = rendered.replace(token, replacement)
        rendered = rendered.replace(token.lower(), replacement)

    # Collapse empty segments or repeated '/' / '-' separators left behind by blank tokens.
    parts = [seg.strip() for seg in rendered.replace("\\", "/").split("/")]
    cleaned_segments = []
    for seg in parts:
        # Strip leading/trailing hyphens left if {FY} or {PREFIX} was blank inside a hyphenated segment.
        collapsed_hyphens = "-".join(piece for piece in seg.split("-") if piece.strip())
        if collapsed_hyphens:
            cleaned_segments.append(collapsed_hyphens)

    if not cleaned_segments:
        fallback = [p for p in (clean_prefix, clean_fy, clean_num) if p]
        return "/".join(fallback)
    return "/".join(cleaned_segments)