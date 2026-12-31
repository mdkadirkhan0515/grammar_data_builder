
from pathlib import Path
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUTPUT = ROOT / "migration_output"
DAILY_LEVEL_ID = 101


def stop(message):
    print(f"\nMIGRATION STOPPED: {message}")
    sys.exit(1)


def main():
    from core.fixture_loader import FixtureLoader
    from core.manifest_manager import ManifestManager
    from core.batch_manager import BatchManager
    from core.pipeline import GrammarDataPipeline

    if OUTPUT.exists():
        stop("migration_output already exists. No files overwritten.")

    manager = ManifestManager(ROOT)
    manifest = manager.load()

    loader = FixtureLoader(ROOT, manager)
    audit = loader.audit()

    if audit["fixture_count"] != 20 or audit["total_rows"] != 400:
        stop("Expected exactly 20 fixtures and 400 rows.")

    # Create an isolated project using a copy of the original manifest.
    OUTPUT.mkdir(parents=True)
    shutil.copy2(ROOT / "manifest.json", OUTPUT / "manifest.json")

    batch_manager = BatchManager(OUTPUT)
    pipeline = GrammarDataPipeline(OUTPUT)

    bucket_map = {
    "level_1": "level_1",
    "level_2": "level_2",
    "level_3": "level_3",
    "daily": "daily",
}

    # Add every fixture to its isolated staging batch.
    for fixture in audit["fixtures"]:
        bucket = fixture["bucket"]
        staging_bucket = bucket_map.get(bucket)

        if staging_bucket is None:
            stop(f"Unsupported bucket: {bucket}")

        level_id = DAILY_LEVEL_ID if bucket == "daily" else fixture["level_id"]

        batch_manager.add_rows(
            bucket=staging_bucket,
            lessons_item_id=fixture["lessons_item_id"],
            rows=fixture["data"],
            level_id=level_id,
        )

    # Generate each bucket through the existing production pipeline.
    for bucket in ("level_1", "level_2", "level_3"):
        result = pipeline.generate_mixed_batch(bucket)
        print(bucket, result)

    result = pipeline.generate_mixed_batch(
        "daily",
        level_id=DAILY_LEVEL_ID,
    )
    print("daily", result)

    # Final output audit.
    output_manifest = ManifestManager(OUTPUT).load()
    json_files = sorted((OUTPUT / "data").rglob("*.json"))

    total_rows = 0
    for path in json_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("data")

        if not isinstance(rows, list):
            stop(f"Invalid generated data: {path}")

        total_rows += len(rows)

    if total_rows != 400:
        stop(f"Expected 400 generated rows, found {total_rows}")

    print("\nMIGRATION BUILD PASSED")
    print("Fixture count:", audit["fixture_count"])
    print("Generated JSON files:", len(json_files))
    print("Generated rows:", total_rows)
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()

