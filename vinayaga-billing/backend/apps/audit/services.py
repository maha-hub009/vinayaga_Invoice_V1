from .models import AuditLog


def log_action(request, action, obj=None, summary="", changes=None):
    user = getattr(request, "user", None)
    authed = bool(user and user.is_authenticated)
    return AuditLog.objects.create(
        organization_id=user.organization_id if authed else None,
        user=user if authed else None,
        action=action,
        object_type=obj.__class__.__name__ if obj is not None else "",
        object_id=str(obj.pk) if obj is not None else "",
        summary=(summary or "")[:255],
        changes=changes or {},
    )


def snapshot(obj, fields):
    return {f: str(v) if (v := getattr(obj, f)) is not None else "" for f in fields}


def diff_changes(before, after, redact=()):
    """{field: [old, new]} for changed fields; fields in `redact` only record that they changed."""
    out = {}
    for field, old in before.items():
        if old != after[field]:
            out[field] = "changed" if field in redact else [old, after[field]]
    return out
