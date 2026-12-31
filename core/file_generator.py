
import json
import os

from pathlib import Path
from datetime import datetime, timedelta, timezone


MAX_PER_FILE = 100
BANGLADESH_TZ = timezone(timedelta(hours=6))


class FileGenerationError(Exception):
    """Content file generation error."""


class FileGenerator:

    BUCKET_NAMES = {
        "daily": "daily",
        "level_1": "level 1",
        "level_2": "level 2",
        "level_3": "level 3",
        "level 1": "level 1",
        "level 2": "level 2",
        "level 3": "level 3",
    }

    REQUIRED_FIELDS = (
        "lessons_item_id",
        "sl_id",
        "col_1_value",
        "col_2_value",
        "col_3_value",
        "source_1_text",
        "source_2_text",
        "source_3_text",
    )

    CONTENT_FIELDS = (
        "col_1_value",
        "col_2_value",
        "col_3_value",
        "source_1_text",
        "source_2_text",
        "source_3_text",
    )

    def __init__(self, project_dir):
        self.project_dir = Path(project_dir).resolve()

    @staticmethod
    def now():
        return datetime.now(
            BANGLADESH_TZ
        ).isoformat()

    @staticmethod
    def split_rows(rows):
        return [
            rows[index:index + MAX_PER_FILE]
            for index in range(0, len(rows), MAX_PER_FILE)
        ]

    @staticmethod
    def get_next_part_number(folder):
        folder = Path(folder)

        folder.mkdir(
            parents=True,
            exist_ok=True
        )

        existing_numbers = []

        for path in folder.glob("part_*.json"):
            try:
                number = int(
                    path.stem.replace("part_", "")
                )

                if number > 0:
                    existing_numbers.append(number)

            except ValueError:
                continue

        return max(existing_numbers, default=0) + 1

    @classmethod
    def normalize_bucket(cls, bucket):
        normalized = cls.BUCKET_NAMES.get(bucket)

        if normalized is None:
            raise FileGenerationError(
                f"অজানা Bucket: {bucket}"
            )

        return normalized

    @classmethod
    def validate_rows(cls, rows):
        if not isinstance(rows, list) or not rows:
            raise FileGenerationError(
                "Content Row খালি অথবা ভুল ফরম্যাট।"
            )

        if len(rows) > MAX_PER_FILE:
            raise FileGenerationError(
                "একটি ফাইলে ১০০টির বেশি Row রাখা যাবে না।"
            )

        for index, row in enumerate(rows, start=1):

            if not isinstance(row, dict):
                raise FileGenerationError(
                    f"Row {index} JSON Object নয়।"
                )

            missing = [
                field
                for field in cls.REQUIRED_FIELDS
                if field not in row
            ]

            if missing:
                raise FileGenerationError(
                    f"Row {index}-এ প্রয়োজনীয় Field নেই: "
                    + ", ".join(missing)
                )

            item_id = row["lessons_item_id"]
            sl_id = row["sl_id"]

            if (
                isinstance(item_id, bool)
                or not isinstance(item_id, int)
                or item_id <= 0
            ):
                raise FileGenerationError(
                    f"Row {index}: lessons_item_id ভুল।"
                )

            if (
                isinstance(sl_id, bool)
                or not isinstance(sl_id, int)
                or sl_id <= 0
            ):
                raise FileGenerationError(
                    f"Row {index}: sl_id ভুল।"
                )

            for field in cls.CONTENT_FIELDS:
                value = row[field]

                if value is None:
                    continue

                if not isinstance(value, str):
                    raise FileGenerationError(
                        f"Row {index}: {field} Text অথবা None হতে হবে।"
                    )

                if not value.strip():
                    raise FileGenerationError(
                        f"Row {index}: {field} খালি String হতে পারবে না।"
                    )

    def resolve_output_folder(self, folder_path):
        relative_folder = Path(folder_path)

        if relative_folder.is_absolute():
            raise FileGenerationError(
                "Output folder অবশ্যই Project directory-এর ভেতরে হতে হবে।"
            )

        output_folder = (
            self.project_dir / relative_folder
        ).resolve()

        if (
            output_folder != self.project_dir
            and self.project_dir not in output_folder.parents
        ):
            raise FileGenerationError(
                "Project directory-এর বাইরে ফাইল তৈরি করা যাবে না।"
            )

        return output_folder

    def write_content_file(
        self,
        rows,
        folder_path,
        bucket,
        level_id,
        file_type,
        part_number,
    ):
        self.validate_rows(rows)

        if (
            isinstance(part_number, bool)
            or not isinstance(part_number, int)
            or part_number <= 0
        ):
            raise FileGenerationError(
                "Part Number সঠিক নয়।"
            )

        if bucket == "daily":

            if (
                isinstance(level_id, bool)
                or not isinstance(level_id, int)
                or level_id < 101
            ):
                raise FileGenerationError(
                    "Daily Level ID সঠিক নয়।"
                )

            if file_type != "content":
                raise FileGenerationError(
                    "Daily file_type অবশ্যই content হতে হবে।"
                )

        else:

            if (
                isinstance(level_id, bool)
                or not isinstance(level_id, int)
                or level_id not in (1, 2, 3)
            ):
                raise FileGenerationError(
                    "Fixed Level ID সঠিক নয়।"
                )

            if file_type != f"level {level_id}":
                raise FileGenerationError(
                    "Fixed Level file_type সঠিক নয়।"
                )

        display_bucket = self.normalize_bucket(bucket)

        output_folder = self.resolve_output_folder(
            folder_path
        )

        output_folder.mkdir(
            parents=True,
            exist_ok=True
        )

        filename = f"part_{part_number}.json"
        output_path = output_folder / filename

        if output_path.exists():
            raise FileGenerationError(
                f"ফাইল আগে থেকেই আছে: {filename}"
            )

        relative_path = (
            Path(folder_path) / filename
        ).as_posix()

        content = {
            "version": 1,
            "last_synced_at": self.now(),
            "bucket": display_bucket,
            "level_id": level_id,
            "file_type": file_type,
            "path": relative_path,
            "count": len(rows),
            "data": rows,
        }

        temp_path = output_path.with_name(
            output_path.name + ".tmp"
        )

        try:
            with temp_path.open(
                "x",
                encoding="utf-8"
            ) as file:

                json.dump(
                    content,
                    file,
                    ensure_ascii=False,
                    indent=2,
                )

                file.flush()
                os.fsync(file.fileno())

            if output_path.exists():
                raise FileGenerationError(
                    f"ফাইল ইতিমধ্যে তৈরি হয়েছে: {filename}"
                )

            temp_path.replace(output_path)

        except Exception:
            if temp_path.exists():
                temp_path.unlink()

            raise

        return {
            "filename": filename,
            "path": relative_path,
            "version": 1,
            "count": len(rows),
            "level_id": level_id,
            "bucket": display_bucket,
            "file_type": file_type,
        }

    def generate_files(
        self,
        rows,
        folder_path,
        bucket,
        level_id,
        file_type,
    ):
        """
        Generate multiple JSON Parts.

        If any Part fails, remove only files created
        by this generation operation.
        """

        if not isinstance(rows, list) or not rows:
            raise FileGenerationError(
                "Generate করার জন্য কোনো Content নেই।"
            )

        display_bucket = self.normalize_bucket(bucket)

        chunks = self.split_rows(rows)

        output_folder = self.resolve_output_folder(
            folder_path
        )

        next_part = self.get_next_part_number(
            output_folder
        )

        generated_files = []
        created_paths = []

        try:
            for index, chunk in enumerate(chunks):

                part_number = next_part + index

                result = self.write_content_file(
                    rows=chunk,
                    folder_path=folder_path,
                    bucket=display_bucket,
                    level_id=level_id,
                    file_type=file_type,
                    part_number=part_number,
                )

                generated_files.append(result)

                created_paths.append(
                    output_folder / result["filename"]
                )

        except Exception as exc:

            rollback_errors = []

            for path in reversed(created_paths):
                try:
                    if path.exists():
                        path.unlink()

                except OSError as rollback_exc:
                    rollback_errors.append(
                        f"{path.name}: {rollback_exc}"
                    )

            message = (
                f"File Generation ব্যর্থ হয়েছে: {exc}"
            )

            if rollback_errors:
                message += (
                    " | Rollback সম্পূর্ণ হয়নি: "
                    + "; ".join(rollback_errors)
                )

            raise FileGenerationError(message) from exc

        return {
            "success": True,
            "bucket": display_bucket,
            "level_id": level_id,
            "total_rows": len(rows),
            "total_files": len(generated_files),
            "files": generated_files,
        }

