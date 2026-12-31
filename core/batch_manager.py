import json
from pathlib import Path


MAX_PER_FILE = 100


class BatchError(Exception):
    """Batch management error."""


class BatchManager:
    CONTENT_FIELDS = (
        "col_1_value", "col_2_value", "col_3_value",
        "source_1_text", "source_2_text", "source_3_text",
    )

    def __init__(self, project_dir):
        self.project_dir = Path(project_dir)
        self.staging_dir = self.project_dir / "staging"
        self.staging_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_item_id(item_id):
        if isinstance(item_id, bool) or not isinstance(item_id, int) or item_id <= 0:
            raise BatchError("lessons_item_id ভুল।")

    def _get_staging_path(self, bucket, level_id=None):
        if bucket == "daily":
            if isinstance(level_id, bool) or not isinstance(level_id, int) or level_id < 101:
                raise BatchError("Daily staging-এর জন্য সঠিক level_id প্রয়োজন।")
            filename = f"daily_level_{level_id}.json"
        elif bucket in ("level_1", "level_2", "level_3"):
            filename = f"{bucket}.json"
        else:
            raise BatchError(f"অজানা bucket: {bucket}")
        return self.staging_dir / filename

    def load_batch(self, bucket, level_id=None):
        path = self._get_staging_path(bucket, level_id)
        if not path.exists():
            return {"bucket": bucket, "level_id": level_id, "data": []}
        try:
            batch = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise BatchError(f"Staging JSON ভুল: {exc}") from exc
        if not isinstance(batch, dict) or not isinstance(batch.get("data"), list):
            raise BatchError("Staging JSON-এর data Array সঠিক নয়।")
        return batch

    def save_batch(self, batch, bucket, level_id=None):
        path = self._get_staging_path(bucket, level_id)
        temp = path.with_suffix(".json.tmp")
        try:
            with temp.open("w", encoding="utf-8") as file:
                json.dump(batch, file, ensure_ascii=False, indent=2)
                file.flush()
            temp.replace(path)
        except Exception:
            if temp.exists():
                temp.unlink()
            raise
        return path

    def add_rows(self, bucket, lessons_item_id, rows, level_id=None, historical_rows=None):
        self._validate_item_id(lessons_item_id)
        if not isinstance(rows, list) or not rows:
            raise BatchError("যোগ করার জন্য Content Row পাওয়া যায়নি।")
        if historical_rows is None:
            historical_rows = []
        elif not isinstance(historical_rows, list):
            raise BatchError("historical_rows অবশ্যই List হতে হবে।")
        batch = self.load_batch(bucket, level_id)
        existing = batch["data"]
        previous = 0
        for old in existing + historical_rows:
            if old.get("lessons_item_id") == lessons_item_id:
                sl = old.get("sl_id")
                if isinstance(sl, bool) or not isinstance(sl, int) or sl <= 0:
                    raise BatchError(f"Grammar ID {lessons_item_id}-এর পুরোনো sl_id ভুল।")
                previous = max(previous, sl)
        added = []
        for offset, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise BatchError(f"Row {offset} সঠিক Object নয়।")
            new = {"lessons_item_id": lessons_item_id, "sl_id": previous + offset}
            for field in self.CONTENT_FIELDS:
                if field not in row:
                    raise BatchError(f"Row {offset}: {field} পাওয়া যায়নি।")
                new[field] = row[field]
            added.append(new)
        batch.update({"bucket": bucket, "level_id": level_id, "data": existing + added})
        self.save_batch(batch, bucket, level_id)
        return {"added_count": len(added), "total_count": len(existing) + len(added), "data": added}

    def get_rows(self, bucket, level_id=None):
        return self.load_batch(bucket, level_id)["data"]

    def get_rows_by_lesson(self, bucket, lessons_item_id, level_id=None):
        self._validate_item_id(lessons_item_id)
        return [r for r in self.get_rows(bucket, level_id) if r.get("lessons_item_id") == lessons_item_id]

    def get_summary(self, bucket, level_id=None):
        rows = self.get_rows(bucket, level_id)
        counts = {}
        for row in rows:
            item = row.get("lessons_item_id")
            counts[item] = counts.get(item, 0) + 1
        return {"bucket": bucket, "level_id": level_id, "total_rows": len(rows),
                "unique_lessons_item_ids": len(counts), "item_counts": counts}

    def remove_rows(self, bucket, level_id, rows_to_remove):
        """Remove only generated rows, identified by (item id, SL)."""
        keys = {(r["lessons_item_id"], r["sl_id"]) for r in rows_to_remove}
        batch = self.load_batch(bucket, level_id)
        before = batch["data"]
        batch["data"] = [r for r in before if (r.get("lessons_item_id"), r.get("sl_id")) not in keys]
        self.save_batch(batch, bucket, level_id)
        return len(before) - len(batch["data"])

    def clear_batch(self, bucket, level_id=None):
        path = self._get_staging_path(bucket, level_id)
        if path.exists():
            path.unlink()
        return True

    def has_batch(self, bucket, level_id=None):
        return self._get_staging_path(bucket, level_id).exists()
