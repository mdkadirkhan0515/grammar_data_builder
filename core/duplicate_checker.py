
import hashlib
import json
import re
import unicodedata

from pathlib import Path


class DuplicateChecker:
    """
    Staging এবং Generated Content-এর Duplicate পরীক্ষা।
    """

    CONTENT_FIELDS = (
        "col_1_value",
        "col_2_value",
        "col_3_value",
        "source_1_text",
        "source_2_text",
        "source_3_text",
    )

    @classmethod
    def create_hash(cls, lessons_item_id, row):
        if (
            isinstance(lessons_item_id, bool)
            or not isinstance(lessons_item_id, int)
            or lessons_item_id <= 0
        ):
            raise ValueError("lessons_item_id ভুল।")

        if not isinstance(row, dict):
            raise ValueError("Row অবশ্যই Dictionary হতে হবে।")

        content = {
            "lessons_item_id": lessons_item_id
        }

        for field in cls.CONTENT_FIELDS:
            value = row.get(field)

            if value is None:
                content[field] = None

            elif isinstance(value, str):
                normalized = unicodedata.normalize("NFC", value)
                normalized = re.sub(r"\s+", " ", normalized).strip()
                content[field] = normalized or None

            else:
                raise ValueError(
                    f"Invalid field value: {field}"
                )

        serialized = json.dumps(
            content,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":")
        )

        return hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()

    @classmethod
    def load_generated_rows(
        cls,
        project_dir,
        folder_path
    ):
        """
        নির্দিষ্ট Output Folder-এর part_*.json
        ফাইল থেকে পূর্বের Generated Row সংগ্রহ।
        """

        project_dir = Path(project_dir).resolve()
        relative_folder = Path(folder_path)

        if relative_folder.is_absolute():
            raise ValueError(
                "Generated Folder অবশ্যই Relative Path হতে হবে।"
            )

        folder = (
            project_dir / relative_folder
        ).resolve()

        if (
            folder != project_dir
            and project_dir not in folder.parents
        ):
            raise ValueError(
                "Project directory-এর বাইরে Generated Data পড়া যাবে না।"
            )

        if not folder.exists():
            return []

        if not folder.is_dir():
            raise ValueError(
                "Generated Output Path একটি Directory নয়।"
            )

        generated_rows = []

        files = sorted(
            folder.glob("part_*.json"),
            key=lambda path: path.name
        )

        for file_path in files:

            if not file_path.is_file():
                continue

            try:
                with file_path.open(
                    "r",
                    encoding="utf-8"
                ) as file:
                    payload = json.load(file)

            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(
                    f"{file_path.name}: Generated JSON পড়া যায়নি: {exc}"
                ) from exc

            if not isinstance(payload, dict):
                raise ValueError(
                    f"{file_path.name}: JSON Object প্রয়োজন।"
                )

            rows = payload.get("data")

            if not isinstance(rows, list):
                raise ValueError(
                    f"{file_path.name}: data Array পাওয়া যায়নি।"
                )

            for index, row in enumerate(rows, start=1):

                if not isinstance(row, dict):
                    raise ValueError(
                        f"{file_path.name}: Row {index} Object নয়।"
                    )

                generated_rows.append(row)

        return generated_rows

    @classmethod
    def find_duplicates(
        cls,
        lessons_item_id,
        new_rows,
        existing_rows
    ):
        """
        Existing এবং নতুন Upload-এর মধ্যে Duplicate পরীক্ষা।
        """

        if not isinstance(new_rows, list):
            raise ValueError("new_rows অবশ্যই List হতে হবে।")

        if not isinstance(existing_rows, list):
            raise ValueError("existing_rows অবশ্যই List হতে হবে।")

        existing_hashes = set()

        for index, row in enumerate(existing_rows, start=1):

            if not isinstance(row, dict):
                continue

            if row.get("lessons_item_id") != lessons_item_id:
                continue

            try:
                row_hash = cls.create_hash(
                    lessons_item_id,
                    row
                )

            except ValueError as exc:
                raise ValueError(
                    f"Existing Row {index}: {exc}"
                ) from exc

            existing_hashes.add(row_hash)

        seen_in_upload = set()

        unique_rows = []
        duplicate_rows = []

        for index, row in enumerate(new_rows, start=1):

            try:
                row_hash = cls.create_hash(
                    lessons_item_id,
                    row
                )

            except ValueError as exc:
                raise ValueError(
                    f"New Row {index}: {exc}"
                ) from exc

            if row_hash in existing_hashes:
                reason = "আগের Existing Content-এর সঙ্গে Duplicate।"

                duplicate_rows.append({
                    "row_number": index,
                    "lessons_item_id": lessons_item_id,
                    "reason": reason
                })

                continue

            if row_hash in seen_in_upload:
                reason = "একই Upload-এর মধ্যে Duplicate।"

                duplicate_rows.append({
                    "row_number": index,
                    "lessons_item_id": lessons_item_id,
                    "reason": reason
                })

                continue

            unique_rows.append(row)
            seen_in_upload.add(row_hash)

        return {
            "unique_rows": unique_rows,
            "duplicate_rows": duplicate_rows,
            "unique_count": len(unique_rows),
            "duplicate_count": len(duplicate_rows)
        }

    @classmethod
    def filter_unique(
        cls,
        lessons_item_id,
        new_rows,
        existing_rows
    ):
        result = cls.find_duplicates(
            lessons_item_id,
            new_rows,
            existing_rows
        )

        return result["unique_rows"]

