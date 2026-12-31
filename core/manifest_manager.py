
import json
from pathlib import Path
from datetime import datetime
from datetime import timedelta, timezone


BANGLADESH_TZ = timezone(timedelta(hours=6))


class ManifestError(Exception):
    """Manifest সংক্রান্ত সমস্যা।"""


class ManifestManager:

    BUCKET_ALIASES = {
        "daily": "daily",
        "level 1": "level_1",
        "level 2": "level_2",
        "level 3": "level_3",
        "level_1": "level_1",
        "level_2": "level_2",
        "level_3": "level_3",
    }

    MANIFEST_BUCKET_KEYS = {
        "daily": "daily",
        "level_1": "level 1",
        "level_2": "level 2",
        "level_3": "level 3",
    }

    def __init__(self, project_dir):
        self.project_dir = Path(project_dir)
        self.manifest_path = self.project_dir / "manifest.json"

    @staticmethod
    def normalize_bucket(bucket_name):
        if not isinstance(bucket_name, str):
            raise ManifestError("Bucket নাম সঠিক নয়।")

        normalized = ManifestManager.BUCKET_ALIASES.get(
            bucket_name.strip().lower()
        )

        if normalized is None:
            raise ManifestError(
                f"অজানা bucket: {bucket_name}"
            )

        return normalized

    @staticmethod
    def manifest_bucket_key(bucket_name):
        normalized = ManifestManager.normalize_bucket(
            bucket_name
        )
        return ManifestManager.MANIFEST_BUCKET_KEYS[normalized]

    def load(self):
        if not self.manifest_path.exists():
            raise ManifestError(
                "manifest.json ফাইল পাওয়া যায়নি।"
            )

        try:
            with self.manifest_path.open(
                "r",
                encoding="utf-8"
            ) as file:
                manifest = json.load(file)

        except json.JSONDecodeError as exc:
            raise ManifestError(
                f"Manifest JSON ভুল: {exc}"
            ) from exc

        if not isinstance(manifest, dict):
            raise ManifestError(
                "Manifest root JSON object হতে হবে।"
            )

        if manifest.get("version") != 3:
            raise ManifestError(
                "Manifest version অবশ্যই 3 হতে হবে।"
            )

        if not isinstance(
            manifest.get("lessons_item"), list
        ):
            raise ManifestError(
                "lessons_item একটি list হতে হবে।"
            )

        if not isinstance(
            manifest.get("buckets"), dict
        ):
            raise ManifestError(
                "buckets একটি object হতে হবে।"
            )

        required_buckets = (
            "daily",
            "level 1",
            "level 2",
            "level 3"
        )

        for key in required_buckets:
            if not isinstance(
                manifest["buckets"].get(key), dict
            ):
                raise ManifestError(
                    f"Manifest bucket '{key}' পাওয়া যায়নি।"
                )

        return manifest

    def save(self, manifest):
        temp_path = self.manifest_path.with_suffix(
            ".json.tmp"
        )

        try:
            with temp_path.open(
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(
                    manifest,
                    file,
                    ensure_ascii=False,
                    indent=2
                )
                file.flush()

            temp_path.replace(self.manifest_path)

        except Exception:
            if temp_path.exists():
                temp_path.unlink()
            raise

    def get_lesson(self, lessons_item_id, manifest=None):
        if (
            isinstance(lessons_item_id, bool)
            or not isinstance(lessons_item_id, int)
            or lessons_item_id <= 0
        ):
            raise ManifestError(
                "lessons_item_id অবশ্যই positive integer হতে হবে।"
            )

        if manifest is None:
            manifest = self.load()

        matches = [
            lesson
            for lesson in manifest["lessons_item"]
            if (
                isinstance(lesson, dict)
                and lesson.get("id") == lessons_item_id
            )
        ]

        if not matches:
            raise ManifestError(
                f"lessons_item_id={lessons_item_id} "
                "Manifest-এ পাওয়া যায়নি।"
            )

        if len(matches) > 1:
            raise ManifestError(
                f"Manifest-এ ID {lessons_item_id} একাধিকবার আছে।"
            )

        return matches[0]

    def get_bucket(self, lesson, manifest=None):
        if manifest is None:
            manifest = self.load()

        if not isinstance(lesson, dict):
            raise ManifestError(
                "Grammar item সঠিক নয়।"
            )

        original_bucket = lesson.get("bucket")

        if not original_bucket:
            raise ManifestError(
                "Grammar item-এর bucket নির্ধারিত নেই।"
            )

        bucket_key = self.normalize_bucket(
            original_bucket
        )

        manifest_key = self.manifest_bucket_key(
            bucket_key
        )

        bucket = manifest["buckets"].get(
            manifest_key
        )

        if not isinstance(bucket, dict):
            raise ManifestError(
                f"'{manifest_key}' bucket পাওয়া যায়নি।"
            )

        return bucket_key, bucket

    def resolve_lesson(
        self,
        lessons_item_id,
        manifest=None
    ):
        """
        lessons_item_id দিয়ে Grammar Item এবং
        তার Bucket/Level স্বয়ংক্রিয়ভাবে নির্ধারণ।
        """

        if manifest is None:
            manifest = self.load()

        lesson = self.get_lesson(
            lessons_item_id,
            manifest
        )

        bucket_key, bucket = self.get_bucket(
            lesson,
            manifest
        )

        result = {
            "lesson": lesson,
            "bucket": bucket_key,
            "manifest_bucket_key": self.manifest_bucket_key(
                bucket_key
            ),
            "headers": self.get_headers(lesson),
        }

        if bucket_key == "daily":
            result.update({
                "level_id": None,
                "file_type": "content",
                "folder_path": bucket.get(
                    "folder_path",
                    "data/daily/"
                )
            })
        else:
            level_id = bucket.get("level_id")

            if (
                isinstance(level_id, bool)
                or not isinstance(level_id, int)
            ):
                raise ManifestError(
                    f"{bucket_key} এর level_id সঠিক নয়।"
                )

            result.update({
                "level_id": level_id,
                "file_type": f"level {level_id}",
                "folder_path": bucket.get(
                    "folder_path",
                    f"data/level_{level_id}/"
                )
            })

        return result

    def get_headers(self, lesson):
        return [
            value if isinstance(value, str) else ""
            for value in [
                lesson.get("col_1_header"),
                lesson.get("col_2_header"),
                lesson.get("col_3_header")
            ]
        ]

    def get_lessons_by_bucket(
        self,
        bucket_name,
        manifest=None
    ):
        if manifest is None:
            manifest = self.load()

        normalized = self.normalize_bucket(
            bucket_name
        )

        return [
            lesson
            for lesson in manifest["lessons_item"]
            if (
                isinstance(lesson, dict)
                and self.normalize_bucket(
                    lesson.get("bucket", "")
                ) == normalized
            )
        ]

    def get_fixed_level_info(
        self,
        lesson,
        manifest=None
    ):
        if manifest is None:
            manifest = self.load()

        bucket_key, bucket = self.get_bucket(
            lesson,
            manifest
        )

        if bucket_key == "daily":
            raise ManifestError(
                "Daily item fixed level নয়।"
            )

        level_id = bucket.get("level_id")

        if (
            isinstance(level_id, bool)
            or not isinstance(level_id, int)
        ):
            raise ManifestError(
                "Fixed level-এর level_id সঠিক নয়।"
            )

        return {
            "bucket": bucket_key,
            "level_id": level_id,
            "file_type": f"level {level_id}",
            "folder_path": bucket["folder_path"]
        }

    def get_next_daily_level_id(self, manifest=None):
        if manifest is None:
            manifest = self.load()

        daily = manifest["buckets"]["daily"]
        levels = daily.get("levels", [])

        if not isinstance(levels, list):
            raise ManifestError(
                "Daily levels একটি list হতে হবে।"
            )

        existing_ids = []

        for level in levels:
            if not isinstance(level, dict):
                continue

            level_id = level.get("level_id")

            if (
                isinstance(level_id, int)
                and not isinstance(level_id, bool)
                and level_id >= 101
            ):
                existing_ids.append(level_id)

        return max(existing_ids, default=100) + 1

    def get_daily_level_info(
        self,
        lesson,
        manifest=None,
        level_id=None
    ):
        if manifest is None:
            manifest = self.load()

        bucket_key, daily = self.get_bucket(
            lesson,
            manifest
        )

        if bucket_key != "daily":
            raise ManifestError(
                "এই Grammar Item Daily bucket-এর নয়।"
            )

        if level_id is None:
            level_id = self.get_next_daily_level_id(
                manifest
            )

        if (
            isinstance(level_id, bool)
            or not isinstance(level_id, int)
            or level_id < 101
        ):
            raise ManifestError(
                "Daily level_id 101 বা তার বেশি হতে হবে।"
            )

        levels = daily.setdefault("levels", [])

        if not isinstance(levels, list):
            raise ManifestError(
                "Daily levels-এর ফরম্যাট ভুল।"
            )

        for level in levels:
            if (
                isinstance(level, dict)
                and level.get("level_id") == level_id
            ):
                return {
                    "bucket": "daily",
                    "level_id": level_id,
                    "file_type": "content",
                    "folder_path": level.get(
                        "folder_path",
                        f"data/daily/level_{level_id}/"
                    )
                }

        return {
            "bucket": "daily",
            "level_id": level_id,
            "file_type": "content",
            "folder_path": (
                f"data/daily/level_{level_id}/"
            )
        }

    def ensure_daily_level(self, manifest, level_id):
        daily = manifest["buckets"].get("daily")

        if not isinstance(daily, dict):
            raise ManifestError(
                "Daily bucket পাওয়া যায়নি।"
            )

        levels = daily.setdefault("levels", [])

        if not isinstance(levels, list):
            raise ManifestError(
                "Daily levels-এর ফরম্যাট ভুল।"
            )

        for level in levels:
            if (
                isinstance(level, dict)
                and level.get("level_id") == level_id
            ):
                return level

        level_entry = {
            "level_id": level_id,
            "folder_path": (
                f"data/daily/level_{level_id}/"
            ),
            "files": []
        }

        levels.append(level_entry)

        return level_entry

    def update_file_record(
        self,
        manifest,
        bucket_key,
        file_path,
        version,
        level_id=None
    ):
        bucket_key = self.normalize_bucket(
            bucket_key
        )

        manifest_key = self.manifest_bucket_key(
            bucket_key
        )

        if bucket_key == "daily":
            if level_id is None:
                raise ManifestError(
                    "Daily file-এর জন্য level_id প্রয়োজন।"
                )

            container = self.ensure_daily_level(
                manifest,
                level_id
            )
        else:
            container = manifest["buckets"].get(
                manifest_key
            )

            if not isinstance(container, dict):
                raise ManifestError(
                    f"Bucket '{manifest_key}' পাওয়া যায়নি।"
                )

        files = container.setdefault("files", [])

        if not isinstance(files, list):
            raise ManifestError(
                "files অবশ্যই একটি list হতে হবে।"
            )

        for record in files:
            if (
                isinstance(record, dict)
                and record.get("path") == file_path
            ):
                record["version"] = version
                record["last_synced_at"] = self.now()
                return record

        record = {
            "path": file_path,
            "version": version,
            "last_synced_at": self.now()
        }

        files.append(record)

        return record

    @staticmethod
    def now():
        return datetime.now(
            BANGLADESH_TZ
        ).isoformat()

    def update_root_timestamp(self, manifest):
        manifest["last_synced_at"] = self.now()

