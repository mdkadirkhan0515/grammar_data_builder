from pathlib import Path

from core.manifest_manager import ManifestManager, ManifestError
from core.json_validator import validate_json_payload, ValidationError
from core.batch_manager import BatchManager, BatchError
from core.duplicate_checker import DuplicateChecker
from core.file_generator import FileGenerator, FileGenerationError


DAILY_REQUIRED_ITEM_IDS = {4, 1, 2, 3, 10, 15, 18}
# Daily output is split into two files per round to keep each file <= 100 rows.
DAILY_PART_GROUPS = (
    (4, 1, 2, 3, 10),
    (15, 18),
)
ROWS_PER_ITEM_PER_PART = 20


class PipelineError(Exception):
    """Pipeline processing error."""


class GrammarDataPipeline:
    def __init__(self, project_dir):
        self.project_dir = Path(project_dir)
        self.manifest_manager = ManifestManager(self.project_dir)
        self.batch_manager = BatchManager(self.project_dir)
        self.file_generator = FileGenerator(self.project_dir)

    def _rollback_generated_files(self, generated_files):
        root = self.project_dir.resolve()
        errors = []
        for info in reversed(generated_files):
            try:
                target = (root / info["path"]).resolve()
                if target != root and root not in target.parents:
                    errors.append(f"Unsafe path: {info['path']}")
                elif target.is_file():
                    target.unlink()
            except (OSError, KeyError) as exc:
                errors.append(str(exc))
        return errors

    def process_upload(self, payload, selected_daily_level_id=None):
        try:
            validated = validate_json_payload(payload, self.manifest_manager)
            item_id, bucket = validated["lessons_item_id"], validated["bucket"]
            manifest = self.manifest_manager.load()
            lesson = self.manifest_manager.get_lesson(item_id, manifest)
            if bucket == "daily":
                if selected_daily_level_id is None:
                    raise PipelineError("Daily Level নির্বাচন করতে হবে।")
                info = self.manifest_manager.get_daily_level_info(lesson, manifest, selected_daily_level_id)
            else:
                info = self.manifest_manager.get_fixed_level_info(lesson, manifest)
            level_id = info["level_id"]
            staging = self.batch_manager.get_rows(bucket, level_id)
            output = self._get_output_info(bucket, level_id, manifest)
            generated = DuplicateChecker.load_generated_rows(self.project_dir, output["folder_path"])
            duplicate_result = DuplicateChecker.find_duplicates(item_id, validated["data"], staging + generated)
            unique = duplicate_result["unique_rows"]
            added = self.batch_manager.add_rows(bucket, item_id, unique, level_id, generated) if unique else {"added_count": 0, "total_count": len(staging)}
            return {
                "success": True,
                "message": "Content Staging-এ জমা হয়েছে." if unique else "নতুন Unique Content পাওয়া যায়নি।",
                "bucket": bucket, "level_id": level_id, "lessons_item_id": item_id,
                "uploaded_count": len(validated["data"]), "added_count": added["added_count"],
                "duplicate_count": duplicate_result["duplicate_count"],
                "duplicate_report": duplicate_result["duplicate_rows"],
                "total_rows": added["total_count"],
            }
        except (ValidationError, ManifestError, BatchError, FileGenerationError, PipelineError):
            raise
        except Exception as exc:
            raise PipelineError(f"Upload processing ব্যর্থ: {exc}") from exc

    def get_staging(self, bucket, level_id=None):
        try:
            rows = self.batch_manager.get_rows(bucket, level_id)
            return {"success": True, "bucket": bucket, "level_id": level_id,
                    "rows": rows, "total_rows": len(rows),
                    "summary": self.batch_manager.get_summary(bucket, level_id)}
        except BatchError as exc:
            raise PipelineError(str(exc)) from exc

    def validate_mixed_batch(self, bucket, rows):
        """Basic staging integrity check; completeness is checked per Part."""
        if not isinstance(rows, list) or not rows:
            raise PipelineError("Staging-এ কোনো Content নেই।")
        for index, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise PipelineError(f"Staging row {index} সঠিক Object নয়।")
            item_id, sl_id = row.get("lessons_item_id"), row.get("sl_id")
            if isinstance(item_id, bool) or not isinstance(item_id, int) or item_id <= 0:
                raise PipelineError(f"Staging row {index}-এ Grammar Item ID ভুল।")
            if isinstance(sl_id, bool) or not isinstance(sl_id, int) or sl_id <= 0:
                raise PipelineError(f"Staging row {index}-এ SL ID ভুল।")
        return True

    def _get_output_info(self, bucket, level_id, manifest):
        if bucket == "daily":
            lessons = self.manifest_manager.get_lessons_by_bucket("daily", manifest)
            if not lessons:
                raise PipelineError("Manifest-এ Daily Grammar Item নেই।")
            info = self.manifest_manager.get_daily_level_info(lessons[0], manifest, level_id)
            return {"folder_path": info["folder_path"], "file_type": "content"}
        key = self.manifest_manager.manifest_bucket_key(bucket)
        bucket_info = manifest["buckets"].get(key)
        if not isinstance(bucket_info, dict):
            raise PipelineError("Manifest Bucket পাওয়া যায়নি।")
        return {"folder_path": bucket_info["folder_path"], "file_type": f"level {level_id}"}

    @staticmethod
    def _rows_for_part(rows, item_ids, start_sl, end_sl):
        wanted = set(item_ids)
        return [r for r in rows if r.get("lessons_item_id") in wanted and start_sl <= r.get("sl_id", 0) <= end_sl]

    def generate_mixed_batch(self, bucket, level_id=None):
        try:
            manifest = self.manifest_manager.load()
            bucket = self.manifest_manager.normalize_bucket(bucket)
            if bucket == "daily":
                if isinstance(level_id, bool) or not isinstance(level_id, int) or level_id < 101:
                    raise PipelineError("সঠিক Daily Level নির্বাচন করুন।")
            else:
                key = self.manifest_manager.manifest_bucket_key(bucket)
                level_id = manifest["buckets"][key]["level_id"]

            staging = self.batch_manager.get_rows(bucket, level_id)
            if not staging:
                raise PipelineError("Staging-এ কোনো Content নেই।")
            output = self._get_output_info(bucket, level_id, manifest)
            generated_rows = DuplicateChecker.load_generated_rows(self.project_dir, output["folder_path"])
            output_folder = self.file_generator.resolve_output_folder(output["folder_path"])
            part_number = self.file_generator.get_next_part_number(output_folder)

            if bucket == "daily":
                # Odd file = first five items; even file = remaining two.
                group_index = (part_number - 1) % 2
                round_number = (part_number + 1) // 2
                item_ids = DAILY_PART_GROUPS[group_index]
                start_sl = (round_number - 1) * ROWS_PER_ITEM_PER_PART + 1
                end_sl = round_number * ROWS_PER_ITEM_PER_PART
            else:
                lessons = self.manifest_manager.get_lessons_by_bucket(bucket, manifest)
                item_ids = tuple(lesson["id"] for lesson in lessons)
                if len(item_ids) not in (4, 5):
                    raise PipelineError(f"{bucket}: Manifest-এ Grammar Item সংখ্যা {len(item_ids)}; প্রত্যাশিত ৪ অথবা ৫।")
                start_sl = (part_number - 1) * ROWS_PER_ITEM_PER_PART + 1
                end_sl = part_number * ROWS_PER_ITEM_PER_PART

            selected = self._rows_for_part(staging, item_ids, start_sl, end_sl)
            expected = {(item, sl) for item in item_ids for sl in range(start_sl, end_sl + 1)}
            actual = {(r.get("lessons_item_id"), r.get("sl_id")) for r in selected}
            missing = sorted(expected - actual)
            if missing:
                missing_by_item = {}
                for item, sl in missing:
                    missing_by_item.setdefault(item, []).append(sl)
                details = "; ".join(f"Item {item}: SL {vals[0]}–{vals[-1]} (মোট {len(vals)}টি)" for item, vals in missing_by_item.items())
                raise PipelineError(f"Part {part_number} অসম্পূর্ণ। প্রয়োজনীয় Item/SL এখনো Staging-এ নেই: {details}")
            if len(actual) != len(expected):
                raise PipelineError("একই Part-এর মধ্যে Duplicate Item/SL পাওয়া গেছে।")

            # Verify continuity for each grammar item across generated and staging data.
            combined = generated_rows + staging
            for item in item_ids:
                ids = sorted(r["sl_id"] for r in combined if r.get("lessons_item_id") == item)
                if len(ids) != len(set(ids)):
                    raise PipelineError(f"Grammar Item {item}: Duplicate SL পাওয়া গেছে।")
                if ids and ids != list(range(1, max(ids) + 1)):
                    raise PipelineError(f"Grammar Item {item}: SL ধারাবাহিক নয়; কোনো gap আছে।")

            result = self.file_generator.generate_files(
                rows=selected, folder_path=output["folder_path"], bucket=bucket,
                level_id=level_id, file_type=output["file_type"])
            files = result["files"]
            try:
                for file_info in files:
                    self.manifest_manager.update_file_record(
                        manifest, bucket, file_info["path"], file_info["version"], level_id)
                self.manifest_manager.update_root_timestamp(manifest)
                self.manifest_manager.save(manifest)
            except Exception as exc:
                rollback_errors = self._rollback_generated_files(files)
                if rollback_errors:
                    raise PipelineError("Manifest save ব্যর্থ; rollback-এ সমস্যা: " + "; ".join(rollback_errors)) from exc
                raise PipelineError(f"Manifest save ব্যর্থ; তৈরি ফাইল rollback করা হয়েছে: {exc}") from exc

            removed = self.batch_manager.remove_rows(bucket, level_id, selected)
            return {"success": True, "message": f"Part {part_number} তৈরি হয়েছে।",
                    "bucket": bucket, "level_id": level_id, "part_number": part_number,
                    "sl_range": [start_sl, end_sl], "item_ids": list(item_ids),
                    "total_rows": len(selected), "total_files": len(files),
                    "removed_from_staging": removed,
                    "remaining_staging_rows": len(self.batch_manager.get_rows(bucket, level_id)),
                    "manifest_updated": True, "files": files}
        except (ManifestError, BatchError, FileGenerationError, PipelineError):
            raise
        except Exception as exc:
            raise PipelineError(f"Generation ব্যর্থ: {exc}") from exc
