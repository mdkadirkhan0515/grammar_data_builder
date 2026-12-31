
import unittest
from pathlib import Path

from core.manifest_manager import ManifestManager
from core.fixture_loader import FixtureLoader

PROJECT_DIR = Path(__file__).resolve().parents[1]

class FixtureDatasetTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.manifest_manager = ManifestManager(PROJECT_DIR)
        cls.fixture_loader = FixtureLoader(
            PROJECT_DIR,
            cls.manifest_manager
        )

        cls.manifest = cls.manifest_manager.load()
        cls.fixtures = cls.fixture_loader.load_all()

    def test_fixture_count(self):
        """Exactly 20 grammar fixture files must exist."""
        self.assertEqual(
            len(self.fixtures),
            20,
            "Expected exactly 20 grammar fixture files."
        )

    def test_manifest_grammar_coverage(self):
        """Every Manifest grammar ID must have one fixture."""
        expected_ids = {
            item["id"]
            for item in self.manifest["lessons_item"]
        }

        actual_ids = {
            fixture["lessons_item_id"]
            for fixture in self.fixtures
        }

        self.assertEqual(
            actual_ids,
            expected_ids,
            "Fixture IDs do not match Manifest grammar IDs."
        )

    def test_no_duplicate_grammar_ids(self):
        """Each grammar ID must appear only once."""
        ids = [
            fixture["lessons_item_id"]
            for fixture in self.fixtures
        ]

        self.assertEqual(
            len(ids),
            len(set(ids)),
            "Duplicate grammar IDs found."
        )

    def test_each_fixture_has_20_rows(self):
        """Every fixture must contain exactly 20 rows."""
        for fixture in self.fixtures:
            with self.subTest(
                grammar_id=fixture["lessons_item_id"]
            ):
                self.assertEqual(
                    fixture["row_count"],
                    20,
                    f"Grammar ID {fixture['lessons_item_id']} "
                    "does not contain 20 rows."
                )

    def test_total_row_count(self):
        """All fixtures must contain 400 rows."""
        total_rows = sum(
            fixture["row_count"]
            for fixture in self.fixtures
        )

        self.assertEqual(
            total_rows,
            400,
            "Expected exactly 400 total grammar rows."
        )

    def test_valid_bucket_names(self):
        """Every fixture must resolve to a supported bucket."""
        valid_buckets = {
            "daily",
            "level_1",
            "level_2",
            "level_3"
        }

        for fixture in self.fixtures:
            with self.subTest(
                grammar_id=fixture["lessons_item_id"]
            ):
                self.assertIn(
                    fixture["bucket"],
                    valid_buckets
                )

    def test_all_rows_have_six_fields(self):
        """Every normalized row must have six data fields."""
        required_fields = {
            "col_1_value",
            "col_2_value",
            "col_3_value",
            "source_1_text",
            "source_2_text",
            "source_3_text"
        }

        for fixture in self.fixtures:
            for row_number, row in enumerate(
                fixture["data"],
                start=1
            ):
                with self.subTest(
                    grammar_id=fixture["lessons_item_id"],
                    row=row_number
                ):
                    self.assertEqual(
                        set(row.keys()),
                        required_fields
                    )

    def test_bucket_distribution(self):
        """Verify grammar fixture distribution by bucket."""
        distribution = {}

        for fixture in self.fixtures:
            bucket = fixture["bucket"]
            distribution[bucket] = (
                distribution.get(bucket, 0) + 1
            )

        self.assertEqual(
            sum(distribution.values()),
            20
        )

        for bucket in (
            "daily",
            "level_1",
            "level_2",
            "level_3"
        ):
            self.assertIn(
                bucket,
                distribution,
                f"Missing fixture bucket: {bucket}"
            )

if __name__ == "__main__":
    unittest.main(verbosity=2)
