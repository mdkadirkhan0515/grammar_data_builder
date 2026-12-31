
import unittest

from core.sl_manager import SLManager


class SLManagerTests(unittest.TestCase):

    def test_first_sl_id_starts_at_one(self):
        result = SLManager.get_next_sl_id([], 9)
        self.assertEqual(result, 1)

    def test_next_sl_id_continues_existing_sequence(self):
        existing = [
            {"lessons_item_id": 9, "sl_id": 1},
            {"lessons_item_id": 9, "sl_id": 2},
            {"lessons_item_id": 9, "sl_id": 3},
        ]

        result = SLManager.get_next_sl_id(existing, 9)
        self.assertEqual(result, 4)

    def test_different_grammar_ids_are_independent(self):
        existing = [
            {"lessons_item_id": 9, "sl_id": 20},
            {"lessons_item_id": 10, "sl_id": 5},
        ]

        self.assertEqual(
            SLManager.get_next_sl_id(existing, 9), 21
        )

        self.assertEqual(
            SLManager.get_next_sl_id(existing, 10), 6
        )

    def test_assign_sl_ids(self):
        existing = [
            {"lessons_item_id": 9, "sl_id": 1},
            {"lessons_item_id": 9, "sl_id": 2},
        ]

        new_rows = [
            {"col_1_value": "A"},
            {"col_1_value": "An"},
            {"col_1_value": "The"},
        ]

        result = SLManager.assign_sl_ids(
            new_rows,
            existing,
            9
        )

        self.assertEqual(
            [row["sl_id"] for row in result],
            [3, 4, 5]
        )

        self.assertTrue(
            all(row["lessons_item_id"] == 9 for row in result)
        )

    def test_assign_does_not_modify_original_rows(self):
        new_rows = [{"col_1_value": "A"}]
        existing = []

        SLManager.assign_sl_ids(new_rows, existing, 9)

        self.assertNotIn("sl_id", new_rows[0])
        self.assertEqual(existing, [])

    def test_validate_complete_sequence(self):
        rows = [
            {"lessons_item_id": 9, "sl_id": 1},
            {"lessons_item_id": 9, "sl_id": 2},
            {"lessons_item_id": 9, "sl_id": 3},
        ]

        self.assertTrue(
            SLManager.validate_sl_ids(rows)
        )

    def test_validate_partial_file_sequence(self):
        rows = [
            {"lessons_item_id": 9, "sl_id": 21},
            {"lessons_item_id": 9, "sl_id": 22},
            {"lessons_item_id": 9, "sl_id": 23},
        ]

        self.assertTrue(
            SLManager.validate_sl_ids(
                rows,
                require_start_at_one=False
            )
        )

    def test_duplicate_sl_id_is_rejected(self):
        rows = [
            {"lessons_item_id": 9, "sl_id": 1},
            {"lessons_item_id": 9, "sl_id": 1},
        ]

        with self.assertRaises(ValueError):
            SLManager.validate_sl_ids(rows)

    def test_invalid_item_id_is_rejected(self):
        with self.assertRaises(ValueError):
            SLManager.get_next_sl_id([], 0)

    def test_invalid_sl_id_is_rejected(self):
        existing = [
            {"lessons_item_id": 9, "sl_id": 0}
        ]

        with self.assertRaises(ValueError):
            SLManager.get_next_sl_id(existing, 9)


if __name__ == "__main__":
    unittest.main(verbosity=2)

