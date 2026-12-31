
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from core.file_generator import (
    FileGenerator,
    FileGenerationError,
    MAX_PER_FILE,
)


class FileGeneratorTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.project_dir = Path(
            self.temp_dir.name
        )

        self.generator = FileGenerator(
            self.project_dir
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    @staticmethod
    def make_row(
        lessons_item_id=1,
        sl_id=1,
        inactive_column=False,
    ):
        return {
            "lessons_item_id": lessons_item_id,
            "sl_id": sl_id,
            "col_1_value": "Example",
            "col_2_value": (
                None if inactive_column else "Example 2"
            ),
            "col_3_value": None,
            "source_1_text": "Source one",
            "source_2_text": (
                None if inactive_column else "Source two"
            ),
            "source_3_text": None,
        }

    def test_valid_row_is_accepted(self):
        rows = [self.make_row()]
        self.generator.validate_rows(rows)

    def test_inactive_none_columns_are_accepted(self):
        rows = [
            self.make_row(inactive_column=True)
        ]
        self.generator.validate_rows(rows)

    def test_empty_rows_are_rejected(self):
        with self.assertRaises(FileGenerationError):
            self.generator.validate_rows([])

    def test_non_list_rows_are_rejected(self):
        with self.assertRaises(FileGenerationError):
            self.generator.validate_rows({})

    def test_more_than_100_rows_are_rejected(self):
        rows = [
            self.make_row(sl_id=index)
            for index in range(1, 102)
        ]

        with self.assertRaises(FileGenerationError):
            self.generator.validate_rows(rows)

    def test_missing_required_field_is_rejected(self):
        row = self.make_row()
        del row["source_1_text"]

        with self.assertRaises(FileGenerationError):
            self.generator.validate_rows([row])

    def test_empty_active_string_is_rejected(self):
        row = self.make_row()
        row["col_1_value"] = "   "

        with self.assertRaises(FileGenerationError):
            self.generator.validate_rows([row])

    def test_invalid_lessons_item_id_is_rejected(self):
        row = self.make_row()
        row["lessons_item_id"] = True

        with self.assertRaises(FileGenerationError):
            self.generator.validate_rows([row])

    def test_invalid_sl_id_is_rejected(self):
        row = self.make_row()
        row["sl_id"] = 0

        with self.assertRaises(FileGenerationError):
            self.generator.validate_rows([row])

    def test_split_rows_respects_100_row_limit(self):
        rows = [
            self.make_row(sl_id=index)
            for index in range(1, 251)
        ]

        chunks = self.generator.split_rows(rows)

        self.assertEqual(len(chunks), 3)
        self.assertEqual(len(chunks[0]), 100)
        self.assertEqual(len(chunks[1]), 100)
        self.assertEqual(len(chunks[2]), 50)

    def test_next_part_number_starts_at_one(self):
        folder = self.project_dir / "data" / "level_1"

        next_part = (
            self.generator.get_next_part_number(folder)
        )

        self.assertEqual(next_part, 1)

    def test_next_part_number_continues_existing_files(self):
        folder = self.project_dir / "data" / "level_1"
        folder.mkdir(parents=True)

        (folder / "part_1.json").touch()
        (folder / "part_2.json").touch()
        (folder / "part_5.json").touch()

        next_part = (
            self.generator.get_next_part_number(folder)
        )

        self.assertEqual(next_part, 6)

    def test_path_traversal_is_rejected(self):
        with self.assertRaises(FileGenerationError):
            self.generator.resolve_output_folder(
                "../outside"
            )

    def test_generate_file_creates_valid_json(self):
        rows = [
            self.make_row(sl_id=1),
            self.make_row(sl_id=2),
        ]

        result = self.generator.generate_files(
            rows=rows,
            folder_path="data/level_1/",
            bucket="level_1",
            level_id=1,
            file_type="level 1",
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["total_rows"], 2)
        self.assertEqual(result["total_files"], 1)

        output_path = (
            self.project_dir
            / "data"
            / "level_1"
            / "part_1.json"
        )

        self.assertTrue(output_path.exists())

        with output_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            content = json.load(file)

        self.assertEqual(content["count"], 2)
        self.assertEqual(len(content["data"]), 2)
        self.assertEqual(content["bucket"], "level 1")

    def test_existing_part_is_not_overwritten(self):
        folder = self.project_dir / "data" / "level_1"
        folder.mkdir(parents=True)

        existing_file = folder / "part_1.json"
        existing_file.write_text(
            '{"original": true}',
            encoding="utf-8",
        )

        with self.assertRaises(FileGenerationError):
            self.generator.write_content_file(
                rows=[self.make_row()],
                folder_path="data/level_1/",
                bucket="level_1",
                level_id=1,
                file_type="level 1",
                part_number=1,
            )

        content = json.loads(
            existing_file.read_text(encoding="utf-8")
        )

        self.assertEqual(content, {"original": True})

    def test_generated_files_respect_maximum_rows(self):
        rows = [
            self.make_row(sl_id=index)
            for index in range(1, 202)
        ]

        result = self.generator.generate_files(
            rows=rows,
            folder_path="data/level_1/",
            bucket="level_1",
            level_id=1,
            file_type="level 1",
        )

        self.assertEqual(result["total_files"], 3)

        for file_info in result["files"]:
            self.assertLessEqual(
                file_info["count"],
                MAX_PER_FILE,
            )

    def test_partial_generation_failure_rolls_back_created_files(self):
        rows = [
            self.make_row(sl_id=index)
            for index in range(1, 202)
        ]

        original_writer = self.generator.write_content_file
        call_count = {"value": 0}

        def failing_writer(*args, **kwargs):
            call_count["value"] += 1

            if call_count["value"] == 2:
                raise FileGenerationError(
                    "Simulated second-file failure"
                )

            return original_writer(*args, **kwargs)

        with patch.object(
            self.generator,
            "write_content_file",
            side_effect=failing_writer,
        ):
            with self.assertRaises(FileGenerationError):
                self.generator.generate_files(
                    rows=rows,
                    folder_path="data/level_1/",
                    bucket="level_1",
                    level_id=1,
                    file_type="level 1",
                )

        output_folder = (
            self.project_dir
            / "data"
            / "level_1"
        )

        self.assertFalse(
            (output_folder / "part_1.json").exists()
        )

        self.assertFalse(
            (output_folder / "part_2.json").exists()
        )


if __name__ == "__main__":
    unittest.main()

