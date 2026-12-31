import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.pipeline import GrammarDataPipeline, PipelineError


DAILY_IDS = {4, 1, 2, 3, 10, 15, 18}

LEVEL_IDS = {
    1: {14, 8, 9, 13, 6},
    2: {5, 7, 16, 17},
    3: {11, 12, 19, 20},
}

DAILY_PART_1 = (4, 1, 2, 3, 10)
DAILY_PART_2 = (15, 18)

DAILY_LEVEL_ID = 101
ROWS_PER_ITEM = 20


def build_manifest():
    """Build a test Manifest using the real project Item mapping."""

    lessons = []

    for level_id, item_ids in LEVEL_IDS.items():
        for item_id in sorted(item_ids):
            lessons.append({
                "id": item_id,
                "sl_id": 1,
                "lessons_text": f"Item {item_id}",
                "icon_name": "test",
                "bucket": f"level {level_id}",
                "col_1_header": "Word",
                "col_2_header": "Meaning",
                "col_3_header": "Example",
            })

    for item_id in sorted(DAILY_IDS):
        lessons.append({
            "id": item_id,
            "sl_id": 1,
            "lessons_text": f"Daily Item {item_id}",
            "icon_name": "test",
            "bucket": "daily",
            "col_1_header": "Word",
            "col_2_header": "Meaning",
            "col_3_header": "Example",
        })

    return {
        "version": 3,
        "last_synced_at": "2026-12-30T10:00:00+06:00",
        "bucket": "",
        "level_id": None,
        "file_type": "",
        "path": "",
        "lessons_item": lessons,
        "buckets": {
            "daily": {
                "bucket_name": "Daily",
                "folder_path": "data/daily/",
                "type": "daily",
                "levels": [],
            },
            "level 1": {
                "bucket_name": "Level 1",
                "folder_path": "data/level_1/",
                "type": "fixed_level",
                "level_id": 1,
                "files": [],
            },
            "level 2": {
                "bucket_name": "Level 2",
                "folder_path": "data/level_2/",
                "type": "fixed_level",
                "level_id": 2,
                "files": [],
            },
            "level 3": {
                "bucket_name": "Level 3",
                "folder_path": "data/level_3/",
                "type": "fixed_level",
                "level_id": 3,
                "files": [],
            },
        },
    }


class PipelineIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project_dir = Path(self.temp_dir.name)

        manifest_path = self.project_dir / "manifest.json"

        with manifest_path.open("w", encoding="utf-8") as file:
            json.dump(
                build_manifest(),
                file,
                ensure_ascii=False,
                indent=2,
            )

        self.pipeline = GrammarDataPipeline(self.project_dir)

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_payload(self, item_id, word, count=1):
        """Create the canonical upload payload using Content."""

        content = []

        for index in range(1, count + 1):
            value = f"{word}-{index}"

            content.append({
                "col_1_value": value,
                "col_2_value": f"{value} meaning",
                "col_3_value": f"{value} example",
                "source_1_text": f"{value} source one",
                "source_2_text": f"{value} source two",
                "source_3_text": f"{value} source three",
            })

        return {
            "lessons_item_id": item_id,
            "Content": content,
        }

    def upload_item(self, item_id, word, count=ROWS_PER_ITEM):
        return self.pipeline.process_upload(
            self.make_payload(item_id, word, count),
            selected_daily_level_id=DAILY_LEVEL_ID
            if item_id in DAILY_IDS
            else None,
        )

    def upload_fixed_part(self, level_id, word_prefix="fixed"):
        for item_id in sorted(LEVEL_IDS[level_id]):
            self.upload_item(
                item_id,
                f"{word_prefix}-{item_id}",
                ROWS_PER_ITEM,
            )

    def upload_daily_part(self, item_ids, word_prefix="daily"):
        for item_id in item_ids:
            self.upload_item(
                item_id,
                f"{word_prefix}-{item_id}",
                ROWS_PER_ITEM,
            )

    # --------------------------------------------------
    # Upload and Staging tests
    # --------------------------------------------------

    def test_upload_adds_rows_to_staging(self):
        item_id = 14

        result = self.pipeline.process_upload(
            self.make_payload(item_id, "apple")
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["uploaded_count"], 1)
        self.assertEqual(result["added_count"], 1)
        self.assertEqual(result["total_rows"], 1)

        staging = self.pipeline.get_staging("level_1", 1)

        self.assertEqual(staging["total_rows"], 1)

    def test_upload_uses_content_key(self):
        payload = self.make_payload(14, "apple")

        self.assertIn("Content", payload)
        self.assertNotIn("data", payload)

        result = self.pipeline.process_upload(payload)

        self.assertTrue(result["success"])
        self.assertEqual(result["added_count"], 1)

    def test_duplicate_upload_is_rejected(self):
        payload = self.make_payload(14, "apple")

        first = self.pipeline.process_upload(payload)
        second = self.pipeline.process_upload(payload)

        self.assertEqual(first["added_count"], 1)
        self.assertEqual(second["added_count"], 0)
        self.assertEqual(second["duplicate_count"], 1)

        staging = self.pipeline.get_staging("level_1", 1)

        self.assertEqual(staging["total_rows"], 1)

    def test_upload_rejects_empty_active_column(self):
        payload = self.make_payload(14, "apple")
        payload["Content"][0]["col_2_value"] = ""

        with self.assertRaises(Exception):
            self.pipeline.process_upload(payload)

    def test_daily_upload_requires_selected_level(self):
        with self.assertRaises(PipelineError):
            self.pipeline.process_upload(
                self.make_payload(4, "daily-word")
            )

    # --------------------------------------------------
    # Fixed Level Part generation tests
    # --------------------------------------------------

    def test_fixed_part_rejects_incomplete_batch(self):
        # Level 1 has five Grammar Items.
        # Four complete Items are not enough.

        for item_id in sorted(LEVEL_IDS[1])[:-1]:
            self.upload_item(
                item_id,
                f"incomplete-{item_id}",
                ROWS_PER_ITEM,
            )

        with self.assertRaises(PipelineError):
            self.pipeline.generate_mixed_batch("level_1", 1)

    def test_fixed_part_generates_exactly_100_rows(self):
        self.upload_fixed_part(1)

        result = self.pipeline.generate_mixed_batch("level_1", 1)

        self.assertTrue(result["success"])
        self.assertEqual(result["part_number"], 1)
        self.assertEqual(result["sl_range"], [1, 20])
        self.assertEqual(result["total_rows"], 100)
        self.assertEqual(result["total_files"], 1)

        self.assertEqual(
            set(result["item_ids"]),
            LEVEL_IDS[1],
        )

        generated_path = (
            self.project_dir
            / "data"
            / "level_1"
            / "part_1.json"
        )

        self.assertTrue(generated_path.exists())

        with generated_path.open("r", encoding="utf-8") as file:
            generated_data = json.load(file)

        self.assertEqual(generated_data["count"], 100)
        self.assertEqual(generated_data["bucket"], "level 1")

        staging = self.pipeline.get_staging("level_1", 1)

        self.assertEqual(staging["total_rows"], 0)

    def test_level_2_generates_80_rows(self):
        self.upload_fixed_part(2)

        result = self.pipeline.generate_mixed_batch("level_2", 2)

        self.assertTrue(result["success"])
        self.assertEqual(result["total_rows"], 80)
        self.assertEqual(result["sl_range"], [1, 20])
        self.assertEqual(set(result["item_ids"]), LEVEL_IDS[2])

    def test_level_3_generates_80_rows(self):
        self.upload_fixed_part(3)

        result = self.pipeline.generate_mixed_batch("level_3", 3)

        self.assertTrue(result["success"])
        self.assertEqual(result["total_rows"], 80)
        self.assertEqual(result["sl_range"], [1, 20])
        self.assertEqual(set(result["item_ids"]), LEVEL_IDS[3])

    def test_manifest_is_updated_after_generation(self):
        self.upload_fixed_part(1)

        result = self.pipeline.generate_mixed_batch("level_1", 1)

        self.assertTrue(result["manifest_updated"])

        manifest = self.pipeline.manifest_manager.load()
        records = manifest["buckets"]["level 1"]["files"]

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0]["path"],
            "data/level_1/part_1.json",
        )

    def test_manifest_save_failure_rolls_back_generated_files(self):
        self.upload_fixed_part(1)

        manifest_path = self.project_dir / "manifest.json"
        original_manifest_bytes = manifest_path.read_bytes()

        generated_path = (
            self.project_dir
            / "data"
            / "level_1"
            / "part_1.json"
        )

        with patch.object(
            self.pipeline.manifest_manager,
            "save",
            side_effect=RuntimeError("simulated manifest save failure"),
        ):
            with self.assertRaises(PipelineError):
                self.pipeline.generate_mixed_batch("level_1", 1)

        self.assertFalse(generated_path.exists())

        self.assertEqual(
            manifest_path.read_bytes(),
            original_manifest_bytes,
        )

        # Failed generation must not remove staging rows.
        staging = self.pipeline.get_staging("level_1", 1)

        self.assertEqual(staging["total_rows"], 100)

    def test_sl_continues_after_generation(self):
        self.upload_fixed_part(1)

        first_result = self.pipeline.generate_mixed_batch(
            "level_1",
            1,
        )

        self.assertEqual(first_result["sl_range"], [1, 20])

        # Upload the next 20 rows for each Item.
        self.upload_fixed_part(1, "second-round")

        staging = self.pipeline.get_staging("level_1", 1)

        self.assertEqual(staging["total_rows"], 100)

        for row in staging["rows"]:
            self.assertGreaterEqual(row["sl_id"], 21)
            self.assertLessEqual(row["sl_id"], 40)

        second_result = self.pipeline.generate_mixed_batch(
            "level_1",
            1,
        )

        self.assertEqual(second_result["part_number"], 2)
        self.assertEqual(second_result["sl_range"], [21, 40])
        self.assertEqual(second_result["total_rows"], 100)

    # --------------------------------------------------
    # Daily Part generation tests
    # --------------------------------------------------

    def test_daily_part_1_rejects_incomplete_group(self):
        # Part 1 requires IDs 4, 1, 2, 3 and 10.
        # Item 10 is intentionally missing.

        self.upload_daily_part(
            (4, 1, 2, 3),
            "daily-incomplete",
        )

        with self.assertRaises(PipelineError):
            self.pipeline.generate_mixed_batch(
                "daily",
                DAILY_LEVEL_ID,
            )

    def test_daily_part_1_generates_100_rows(self):
        self.upload_daily_part(DAILY_PART_1)

        result = self.pipeline.generate_mixed_batch(
            "daily",
            DAILY_LEVEL_ID,
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["part_number"], 1)
        self.assertEqual(result["sl_range"], [1, 20])
        self.assertEqual(result["total_rows"], 100)
        self.assertEqual(set(result["item_ids"]), set(DAILY_PART_1))

        generated_path = (
            self.project_dir
            / "data"
            / "daily"
            / f"level_{DAILY_LEVEL_ID}"
            / "part_1.json"
        )

        self.assertTrue(generated_path.exists())

        staging = self.pipeline.get_staging(
            "daily",
            DAILY_LEVEL_ID,
        )

        self.assertEqual(staging["total_rows"], 0)

    def test_daily_part_2_generates_40_rows(self):
        # Upload all seven Items.
        self.upload_daily_part(DAILY_PART_1)
        self.upload_daily_part(DAILY_PART_2)

        # First file: five Items, 100 rows.
        first_result = self.pipeline.generate_mixed_batch(
            "daily",
            DAILY_LEVEL_ID,
        )

        self.assertEqual(first_result["part_number"], 1)
        self.assertEqual(first_result["total_rows"], 100)

        # Second file: remaining two Items, 40 rows.
        second_result = self.pipeline.generate_mixed_batch(
            "daily",
            DAILY_LEVEL_ID,
        )

        self.assertEqual(second_result["part_number"], 2)
        self.assertEqual(second_result["sl_range"], [1, 20])
        self.assertEqual(second_result["total_rows"], 40)
        self.assertEqual(set(second_result["item_ids"]), set(DAILY_PART_2))

        generated_path = (
            self.project_dir
            / "data"
            / "daily"
            / f"level_{DAILY_LEVEL_ID}"
            / "part_2.json"
        )

        self.assertTrue(generated_path.exists())

        staging = self.pipeline.get_staging(
            "daily",
            DAILY_LEVEL_ID,
        )

        self.assertEqual(staging["total_rows"], 0)

    def test_daily_manifest_records_both_parts(self):
        self.upload_daily_part(DAILY_PART_1)
        self.upload_daily_part(DAILY_PART_2)

        self.pipeline.generate_mixed_batch("daily", DAILY_LEVEL_ID)
        self.pipeline.generate_mixed_batch("daily", DAILY_LEVEL_ID)

        manifest = self.pipeline.manifest_manager.load()
        levels = manifest["buckets"]["daily"]["levels"]

        self.assertEqual(len(levels), 1)
        self.assertEqual(levels[0]["level_id"], DAILY_LEVEL_ID)
        self.assertEqual(len(levels[0]["files"]), 2)

    def test_daily_next_round_uses_sl_21_to_40(self):
        # Complete first Daily round.
        self.upload_daily_part(DAILY_PART_1)
        self.upload_daily_part(DAILY_PART_2)

        self.pipeline.generate_mixed_batch("daily", DAILY_LEVEL_ID)
        self.pipeline.generate_mixed_batch("daily", DAILY_LEVEL_ID)

        # Upload the next round for all seven Items.
        self.upload_daily_part(DAILY_PART_1, "daily-round-2")
        self.upload_daily_part(DAILY_PART_2, "daily-round-2")

        first_group_result = self.pipeline.generate_mixed_batch(
            "daily",
            DAILY_LEVEL_ID,
        )

        self.assertEqual(first_group_result["part_number"], 3)
        self.assertEqual(first_group_result["sl_range"], [21, 40])
        self.assertEqual(first_group_result["total_rows"], 100)

        second_group_result = self.pipeline.generate_mixed_batch(
            "daily",
            DAILY_LEVEL_ID,
        )

        self.assertEqual(second_group_result["part_number"], 4)
        self.assertEqual(second_group_result["sl_range"], [21, 40])
        self.assertEqual(second_group_result["total_rows"], 40)


if __name__ == "__main__":
    unittest.main()
