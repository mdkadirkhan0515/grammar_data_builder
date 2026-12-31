
import json
import tempfile
import unittest
from pathlib import Path

from core.batch_manager import BatchManager, BatchError


class BatchManagerTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project_dir = Path(self.temp_dir.name)

        self.manager = BatchManager(self.project_dir)

        self.row = {
            "col_1_value": "Apple",
            "col_2_value": "Fruit",
            "col_3_value": "আপেল",
            "source_1_text": "I eat an apple.",
            "source_2_text": "Apple is a fruit.",
            "source_3_text": "আমি আপেল খাই।",
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_first_sl_id_starts_at_one(self):
        result = self.manager.add_rows(
            "level_1", 1, [self.row]
        )

        self.assertEqual(result["data"][0]["sl_id"], 1)

    def test_sl_id_continues_from_staging(self):
        self.manager.add_rows(
            "level_1", 1, [self.row, self.row]
        )

        result = self.manager.add_rows(
            "level_1", 1, [self.row]
        )

        self.assertEqual(result["data"][0]["sl_id"], 3)

    def test_sl_id_continues_from_historical_rows(self):
        historical = [
            {
                "lessons_item_id": 1,
                "sl_id": 20,
            }
        ]

        result = self.manager.add_rows(
            "level_1",
            1,
            [self.row],
            historical_rows=historical,
        )

        self.assertEqual(result["data"][0]["sl_id"], 21)

    def test_sl_id_uses_highest_staging_and_historical_id(self):
        self.manager.add_rows(
            "level_1",
            1,
            [self.row, self.row],
        )

        historical = [
            {
                "lessons_item_id": 1,
                "sl_id": 10,
            }
        ]

        result = self.manager.add_rows(
            "level_1",
            1,
            [self.row],
            historical_rows=historical,
        )

        self.assertEqual(result["data"][0]["sl_id"], 11)

    def test_different_grammar_ids_are_independent(self):
        historical = [
            {
                "lessons_item_id": 2,
                "sl_id": 50,
            }
        ]

        result = self.manager.add_rows(
            "level_1",
            1,
            [self.row],
            historical_rows=historical,
        )

        self.assertEqual(result["data"][0]["sl_id"], 1)

    def test_multiple_new_rows_get_sequential_ids(self):
        historical = [
            {
                "lessons_item_id": 1,
                "sl_id": 5,
            }
        ]

        result = self.manager.add_rows(
            "level_1",
            1,
            [self.row, self.row, self.row],
            historical_rows=historical,
        )

        ids = [
            row["sl_id"]
            for row in result["data"]
        ]

        self.assertEqual(ids, [6, 7, 8])

    def test_staging_data_is_saved(self):
        self.manager.add_rows(
            "level_1", 1, [self.row]
        )

        rows = self.manager.get_rows("level_1")

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["lessons_item_id"], 1)

    def test_empty_rows_rejected(self):
        with self.assertRaises(BatchError):
            self.manager.add_rows(
                "level_1", 1, []
            )

    def test_invalid_item_id_rejected(self):
        with self.assertRaises(BatchError):
            self.manager.add_rows(
                "level_1", 0, [self.row]
            )

    def test_invalid_historical_sl_id_rejected(self):
        historical = [
            {
                "lessons_item_id": 1,
                "sl_id": 0,
            }
        ]

        with self.assertRaises(BatchError):
            self.manager.add_rows(
                "level_1",
                1,
                [self.row],
                historical_rows=historical,
            )

    def test_non_list_historical_rows_rejected(self):
        with self.assertRaises(BatchError):
            self.manager.add_rows(
                "level_1",
                1,
                [self.row],
                historical_rows={},
            )

    def test_clear_batch(self):
        self.manager.add_rows(
            "level_1", 1, [self.row]
        )

        self.assertTrue(
            self.manager.clear_batch("level_1")
        )

        self.assertEqual(
            self.manager.get_rows("level_1"),
            [],
        )

    def test_daily_staging_is_separate(self):
        self.manager.add_rows(
            "daily",
            1,
            [self.row],
            level_id=101,
        )

        self.assertEqual(
            len(self.manager.get_rows("daily", 101)),
            1,
        )

        self.assertEqual(
            self.manager.get_rows("daily", 102),
            [],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

