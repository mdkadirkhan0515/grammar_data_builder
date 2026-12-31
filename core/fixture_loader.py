
import json
from pathlib import Path


class FixtureError(Exception):
    """Fixture Dataset সংক্রান্ত সমস্যা।"""


class FixtureLoader:

    CONTENT_FIELDS = (
        "col_1_value",
        "col_2_value",
        "col_3_value",
        "source_1_text",
        "source_2_text",
        "source_3_text",
    )

    def __init__(self, project_dir, manifest_manager):
        self.project_dir = Path(project_dir)
        self.fixture_dir = self.project_dir / "tests"
        self.manifest_manager = manifest_manager

    def _load_json(self, file_path):
        try:
            with file_path.open("r", encoding="utf-8") as file:
                return json.load(file)

        except json.JSONDecodeError as exc:
            raise FixtureError(
                f"{file_path.name}: Invalid JSON: {exc}"
            ) from exc

        except OSError as exc:
            raise FixtureError(
                f"{file_path.name}: File read failed: {exc}"
            ) from exc

    def _validate_row(self, row, row_number, headers, file_name):
        if not isinstance(row, dict):
            raise FixtureError(
                f"{file_name}: Row {row_number} অবশ্যই Object হতে হবে।"
            )

        validated = {}

        for column in range(1, 4):
            value_field = f"col_{column}_value"
            source_field = f"source_{column}_text"

            active = bool(headers[column - 1].strip())

            value = row.get(value_field)
            source = row.get(source_field)

            if active:
                if not isinstance(value, str) or not value.strip():
                    raise FixtureError(
                        f"{file_name}: Row {row_number}: "
                        f"{value_field} খালি বা ভুল।"
                    )

                if not isinstance(source, str) or not source.strip():
                    raise FixtureError(
                        f"{file_name}: Row {row_number}: "
                        f"{source_field} খালি বা ভুল।"
                    )

                validated[value_field] = value.strip()
                validated[source_field] = source.strip()

            else:
                if value not in (None, ""):
                    raise FixtureError(
                        f"{file_name}: Row {row_number}: "
                        f"Inactive {value_field}-এ Data আছে।"
                    )

                if source not in (None, ""):
                    raise FixtureError(
                        f"{file_name}: Row {row_number}: "
                        f"Inactive {source_field}-এ Data আছে।"
                    )

                validated[value_field] = None
                validated[source_field] = None

        return validated

    def load_file(self, file_path, manifest=None):
        file_path = Path(file_path)

        if manifest is None:
            manifest = self.manifest_manager.load()

        payload = self._load_json(file_path)

        if not isinstance(payload, dict):
            raise FixtureError(
                f"{file_path.name}: Root অবশ্যই Object হতে হবে।"
            )

        lessons_item_id = payload.get("lessons_item_id")

        if (
            isinstance(lessons_item_id, bool)
            or not isinstance(lessons_item_id, int)
            or lessons_item_id <= 0
        ):
            raise FixtureError(
                f"{file_path.name}: lessons_item_id ভুল।"
            )

        try:
            resolved = self.manifest_manager.resolve_lesson(
                lessons_item_id,
                manifest
            )
        except Exception as exc:
            raise FixtureError(
                f"{file_path.name}: Manifest resolution failed: {exc}"
            ) from exc

        headers = resolved["headers"]

        content = payload.get("Content")

        if not isinstance(content, list) or not content:
            raise FixtureError(
                f"{file_path.name}: Content খালি অথবা Array নয়।"
            )

        validated_rows = []

        for row_number, row in enumerate(content, start=1):
            validated_rows.append(
                self._validate_row(
                    row,
                    row_number,
                    headers,
                    file_path.name
                )
            )

        return {
            "lessons_item_id": lessons_item_id,
            "bucket": resolved["bucket"],
            "level_id": resolved["level_id"],
            "file_type": resolved["file_type"],
            "headers": headers,
            "data": validated_rows,
            "row_count": len(validated_rows),
            "source_file": file_path.name,
        }

    def load_all(self):
        if not self.fixture_dir.is_dir():
            raise FixtureError("tests/ Fixture Folder পাওয়া যায়নি।")

        files = sorted(self.fixture_dir.glob("*.json"))

        if not files:
            raise FixtureError("কোনো JSON Fixture পাওয়া যায়নি।")

        manifest = self.manifest_manager.load()

        results = []
        seen_ids = {}

        for file_path in files:
            result = self.load_file(file_path, manifest)

            lessons_item_id = result["lessons_item_id"]

            if lessons_item_id in seen_ids:
                raise FixtureError(
                    f"Duplicate Grammar ID {lessons_item_id}: "
                    f"{seen_ids[lessons_item_id]} এবং "
                    f"{file_path.name}"
                )

            seen_ids[lessons_item_id] = file_path.name
            results.append(result)

        return results

    def audit(self):
        fixtures = self.load_all()

        bucket_summary = {}

        for fixture in fixtures:
            bucket = fixture["bucket"]

            if bucket not in bucket_summary:
                bucket_summary[bucket] = {
                    "file_count": 0,
                    "row_count": 0,
                    "grammar_ids": [],
                }

            summary = bucket_summary[bucket]

            summary["file_count"] += 1
            summary["row_count"] += fixture["row_count"]
            summary["grammar_ids"].append(
                fixture["lessons_item_id"]
            )

        return {
            "status": "passed",
            "fixture_count": len(fixtures),
            "total_rows": sum(
                item["row_count"] for item in fixtures
            ),
            "buckets": bucket_summary,
            "fixtures": fixtures,
        }

