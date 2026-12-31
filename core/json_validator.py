import unicodedata


class ValidationError(Exception):
    """JSON validation error."""


CONTENT_FIELDS = (
    "col_1_value", "col_2_value", "col_3_value",
    "source_1_text", "source_2_text", "source_3_text",
)


def _is_active_header(value):
    return isinstance(value, str) and bool(value.strip())


def _clean_text(value):
    return unicodedata.normalize("NFC", value).strip()


def _validate_row(row, index, headers):
    if not isinstance(row, dict):
        raise ValidationError(f"Row {index}: Object হতে হবে।")
    validated = {}
    for column in range(1, 4):
        value_field = f"col_{column}_value"
        source_field = f"source_{column}_text"
        active = _is_active_header(headers[column - 1])
        value, source = row.get(value_field), row.get(source_field)
        if active:
            if not isinstance(value, str) or not value.strip():
                raise ValidationError(f"Row {index}: {value_field} খালি বা ভুল।")
            if not isinstance(source, str) or not source.strip():
                raise ValidationError(f"Row {index}: {source_field} খালি বা ভুল।")
            validated[value_field] = _clean_text(value)
            validated[source_field] = _clean_text(source)
        else:
            if value not in (None, "") or source not in (None, ""):
                raise ValidationError(f"Row {index}: নিষ্ক্রিয় Column-এ Data আছে।")
            validated[value_field] = None
            validated[source_field] = None
    return validated


def validate_json_payload(payload, manifest_manager):
    """Validate browser upload using the canonical Content array."""
    if not isinstance(payload, dict):
        raise ValidationError("JSON-এর Root অবশ্যই Object হতে হবে।")
    item_id = payload.get("lessons_item_id")
    if isinstance(item_id, bool) or not isinstance(item_id, int) or item_id <= 0:
        raise ValidationError("lessons_item_id অবশ্যই positive integer হতে হবে।")
    if "data" in payload:
        raise ValidationError("Upload JSON-এ 'data' নয়, 'Content' Array ব্যবহার করুন।")
    resolved = manifest_manager.resolve_lesson(item_id)
    headers = resolved.get("headers")
    if not isinstance(headers, list) or len(headers) != 3:
        raise ValidationError("Manifest-এর Column Header সঠিক নয়।")
    if not any(_is_active_header(h) for h in headers):
        raise ValidationError("Grammar Item-এর কোনো সক্রিয় Column Header নেই।")
    content = payload.get("Content")
    if not isinstance(content, list):
        raise ValidationError("Content অবশ্যই একটি JSON Array হতে হবে।")
    if not content:
        raise ValidationError("Content Array খালি রাখা যাবে না।")
    rows = [_validate_row(row, i, headers) for i, row in enumerate(content, 1)]
    return {
        "lessons_item_id": item_id,
        "bucket": resolved["bucket"],
        "level_id": resolved["level_id"],
        "file_type": resolved["file_type"],
        "headers": headers,
        "data": rows,
        "row_count": len(rows),
    }
