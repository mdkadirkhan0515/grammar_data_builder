
import json
import tempfile
import unittest
from pathlib import Path

from core.duplicate_checker import DuplicateChecker


class DuplicateCheckerTests(unittest.TestCase):

    def setUp(self):
        self.row = {
            "col_1_value": "Apple",
            "col_2_value": "Fruit",
            "col_3_value": "আপেল",
            "source_1_text": "I eat an apple.",
            "source_2_text": "Apple is a fruit.",
            "source_3_text": "আমি আপেল খাই।",
        }

    def test_same_content_has_same_hash(self):
        first = DuplicateChecker.create_hash(1, self.row)
        second = DuplicateChecker.create_hash(1, self.row)

        self.assertEqual(first, second)

    def test_different_grammar_ids_have_different_hash(self):
        first = DuplicateChecker.create_hash(1, self.row)
        second = DuplicateChecker.create_hash(2, self.row)

        self.assertNotEqual(first, second)

    def test_whitespace_is_normalized(self):
        changed = dict(self.row)
        changed["col_1_value"] = "  Apple  "

        first = DuplicateChecker.create_hash(1, self.row)
        second = DuplicateChecker.create_hash(1, changed)

        self.assertEqual(first, second)

    def test_empty_string_and_none_are_equivalent(self):
        first_row = dict(self.row)
        second_row = dict(self.row)

        first_row["col_3_value"] = None
        second_row["col_3_value"] = ""

        first = DuplicateChecker.create_hash(1, first_row)
        second = DuplicateChecker.create_hash(1, second_row)

        self.assertEqual(first, second)

    def test_invalid_lessons_item_id_rejected(self):
        with self.assertRaises(ValueError):
            DuplicateChecker.create_hash(0, self.row)

        with self.assertRaises(ValueError):
            DuplicateChecker.create_hash(True, self.row)

    def test_invalid_row_rejected(self):
        with self.assertRaises(ValueError):
            DuplicateChecker.create_hash(1, [])

    def test_duplicate_against_existing_rows(self):
        existing = [{
            "lessons_item_id": 1,
            **self.row,
        }]

        result = DuplicateChecker.find_duplicates(
            1,
            [self.row],
            existing,
        )

        self.assertEqual(result["unique_count"], 0)
        self.assertEqual(result["duplicate_count"], 1)

    def test_duplicate_inside_same_upload(self):
        result = DuplicateChecker.find_duplicates(
            1,
            [self.row, dict(self.row)],
            [],
        )

        self.assertEqual(result["unique_count"], 1)
        self.assertEqual(result["duplicate_count"], 1)

    def test_different_grammar_content_is_independent(self):
        existing = [{
            "lessons_item_id": 2,
            **self.row,
        }]

        result = DuplicateChecker.find_duplicates(
            1,
            [self.row],
            existing,
        )

        self.assertEqual(result["unique_count"], 1)
        self.assertEqual(result["duplicate_count"], 0)

    def test_filter_unique(self):
        result = DuplicateChecker.filter_unique(
            1,
            [self.row, dict(self.row)],
            [],
        )

        self.assertEqual(len(result), 1)

    def test_load_generated_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            folder = project / "data" / "level_1"
            folder.mkdir(parents=True)

            payload = {
                "data": [{
                    "lessons_item_id": 1,
                    "sl_id": 1,
                    **self.row,
                }]
            }

            (folder / "part_1.json").write_text(
                json.dumps(payload),
                encoding="utf-8",
            )

            rows = DuplicateChecker.load_generated_rows(
                project,
                "data/level_1",
            )

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["lessons_item_id"], 1)

    def test_missing_folder_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as temp:
            rows = DuplicateChecker.load_generated_rows(
                temp,
                "data/not_created",
            )

            self.assertEqual(rows, [])

    def test_invalid_json_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            folder = project / "data"
            folder.mkdir()

            (folder / "part_1.json").write_text(
                "{invalid json",
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                DuplicateChecker.load_generated_rows(
                    project,
                    "data",
                )

    def test_invalid_data_array_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            folder = project / "data"
            folder.mkdir()

            (folder / "part_1.json").write_text(
                '{"data": {}}',
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                DuplicateChecker.load_generated_rows(
                    project,
                    "data",
                )

    def test_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                DuplicateChecker.load_generated_rows(
                    temp,
                    "../outside",
                )

    def test_absolute_folder_path_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                DuplicateChecker.load_generated_rows(
                    temp,
                    "/tmp/outside",
                )


if __name__ == "__main__":
    unittest.main()

