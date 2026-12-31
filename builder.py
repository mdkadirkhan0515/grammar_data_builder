
import json
from pathlib import Path

from flask import (
    Flask,
    jsonify,
    render_template,
    request
)

from core.pipeline import (
    GrammarDataPipeline,
    PipelineError
)

from core.manifest_manager import ManifestError
from core.json_validator import (
    validate_json_payload,
    ValidationError
)
from core.batch_manager import BatchError
from core.file_generator import FileGenerationError


BASE_DIR = Path(__file__).resolve().parent

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static"
)

app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

pipeline = GrammarDataPipeline(BASE_DIR)


def success(data, status=200):
    return jsonify({
        "success": True,
        "result": data
    }), status


def failure(message, status=400):
    return jsonify({
        "success": False,
        "error": str(message)
    }), status


def read_json_upload():
    """
    Browser multipart upload অথবা JSON request গ্রহণ।
    """

    if "file" in request.files:
        uploaded_file = request.files["file"]

        if not uploaded_file.filename:
            raise ValueError(
                "কোনো ফাইল নির্বাচন করা হয়নি।"
            )

        try:
            content = uploaded_file.read().decode(
                "utf-8-sig"
            )
        except UnicodeDecodeError as exc:
            raise ValueError(
                "ফাইলটি UTF-8 JSON হতে হবে।"
            ) from exc

        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"JSON Format ভুল: {exc}"
            ) from exc

    payload = request.get_json(silent=True)

    if payload is None:
        raise ValueError(
            "JSON File অথবা JSON Body প্রয়োজন।"
        )

    return payload


def get_daily_level_id():
    """
    Daily Level-এর ID গ্রহণ।
    """

    value = request.form.get(
        "selected_daily_level_id"
    )

    if value is None:
        value = request.form.get("level_id")

    if value is None:
        json_body = request.get_json(silent=True) or {}

        value = json_body.get(
            "selected_daily_level_id",
            json_body.get("level_id")
        )

    if value in (None, ""):
        return None

    try:
        return int(value)
    except (ValueError, TypeError):
        raise ValueError(
            "Daily Level ID অবশ্যই Integer হতে হবে।"
        )


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/api/health", methods=["GET"])
def health():
    return success({
        "status": "running",
        "application": "Grammar Data Builder",
        "manifest_version": 3
    })


@app.route("/api/manifest", methods=["GET"])
def get_manifest():
    try:
        manifest = pipeline.manifest_manager.load()

        return success({
            "manifest": manifest
        })

    except ManifestError as exc:
        return failure(exc, 500)


@app.route("/api/preview", methods=["POST"])
def preview_upload():
    """
    JSON File Preview।
    এখানে Staging পরিবর্তন হবে না।
    """

    try:
        payload = read_json_upload()

        validated = validate_json_payload(
            payload,
            pipeline.manifest_manager
        )

        lessons_item_id = validated[
            "lessons_item_id"
        ]

        lesson = pipeline.manifest_manager.get_lesson(
            lessons_item_id
        )

        return success({
            "lessons_item_id": lessons_item_id,
            "lessons_text": lesson.get(
                "lessons_text", ""
            ),
            "bucket": validated["bucket"],
            "file_type": validated["file_type"],
            "headers": pipeline.manifest_manager.get_headers(
                lesson
            ),
            "row_count": validated["row_count"],
            "data": validated["data"]
        })

    except (
        ValueError,
        ValidationError,
        ManifestError
    ) as exc:
        return failure(exc)


@app.route("/api/submit", methods=["POST"])
def submit_upload():
    """
    JSON File যাচাই করে Staging-এ জমা।
    Bucket lessons_item_id থেকে নির্ধারিত হবে।
    """

    try:
        payload = read_json_upload()

        lesson_id = payload.get(
            "lessons_item_id"
        ) if isinstance(payload, dict) else None

        if (
            isinstance(lesson_id, bool)
            or not isinstance(lesson_id, int)
        ):
            raise ValueError(
                "সঠিক lessons_item_id পাওয়া যায়নি।"
            )

        resolved = pipeline.manifest_manager.resolve_lesson(
            lesson_id
        )

        selected_daily_level_id = None

        if resolved["bucket"] == "daily":
            selected_daily_level_id = get_daily_level_id()

        result = pipeline.process_upload(
            payload,
            selected_daily_level_id=selected_daily_level_id
        )

        return success(result)

    except (
        ValueError,
        ValidationError,
        ManifestError,
        BatchError,
        PipelineError
    ) as exc:
        return failure(exc)

    except Exception as exc:
        app.logger.exception(
            "Upload processing error"
        )
        return failure(
            f"Upload ব্যর্থ হয়েছে: {exc}",
            500
        )


@app.route("/api/staging", methods=["GET"])
def get_staging():
    """
    Bucket এবং Level অনুযায়ী Staging Content।
    """

    try:
        bucket = request.args.get("bucket")

        if not bucket:
            return failure(
                "Bucket প্রয়োজন।"
            )

        bucket = (
            pipeline.manifest_manager.normalize_bucket(
                bucket
            )
        )

        level_id = request.args.get("level_id")

        if bucket == "daily":

            if level_id is None:
                return failure(
                    "Daily Level ID প্রয়োজন।"
                )

            level_id = int(level_id)

        else:

            manifest = (
                pipeline.manifest_manager.load()
            )

            manifest_key = (
                pipeline.manifest_manager.manifest_bucket_key(
                    bucket
                )
            )

            level_id = manifest[
                "buckets"
            ][manifest_key]["level_id"]

        result = pipeline.get_staging(
            bucket,
            level_id
        )

        return success(result)

    except (
        ValueError,
        ManifestError,
        BatchError,
        PipelineError
    ) as exc:
        return failure(exc)


@app.route("/api/generate", methods=["POST"])
def generate_batch():
    """
    Mixed Batch Generation।
    """

    try:
        body = request.get_json(silent=True)

        if not isinstance(body, dict):
            return failure(
                "JSON request body প্রয়োজন।"
            )

        bucket = body.get("bucket")

        if not bucket:
            return failure(
                "Bucket নির্বাচন করা হয়নি।"
            )

        bucket = (
            pipeline.manifest_manager.normalize_bucket(
                bucket
            )
        )

        level_id = body.get("level_id")

        if bucket == "daily":
            if level_id is None:
                return failure(
                    "Daily Level ID প্রয়োজন।"
                )

            level_id = int(level_id)

        result = pipeline.generate_mixed_batch(
            bucket=bucket,
            level_id=level_id
        )

        return success(result)

    except (
        ValueError,
        ManifestError,
        BatchError,
        FileGenerationError,
        PipelineError
    ) as exc:
        return failure(exc)

    except Exception as exc:
        app.logger.exception(
            "Batch generation error"
        )
        return failure(
            f"Generation ব্যর্থ হয়েছে: {exc}",
            500
        )


@app.route("/api/content", methods=["GET"])
def get_content():
    """
    নির্দিষ্ট Grammar Item-এর Content Row।
    """

    try:
        bucket = request.args.get("bucket")
        lessons_item_id = request.args.get(
            "lessons_item_id",
            type=int
        )

        if not bucket:
            return failure(
                "Bucket প্রয়োজন।"
            )

        if lessons_item_id is None:
            return failure(
                "lessons_item_id প্রয়োজন।"
            )

        bucket = (
            pipeline.manifest_manager.normalize_bucket(
                bucket
            )
        )

        level_id = request.args.get(
            "level_id",
            type=int
        )

        if bucket == "daily":

            if level_id is None:
                return failure(
                    "Daily Level ID প্রয়োজন।"
                )

        else:

            manifest = (
                pipeline.manifest_manager.load()
            )

            manifest_key = (
                pipeline.manifest_manager.manifest_bucket_key(
                    bucket
                )
            )

            level_id = manifest[
                "buckets"
            ][manifest_key]["level_id"]

        result = pipeline.get_content_rows(
            bucket=bucket,
            lessons_item_id=lessons_item_id,
            level_id=level_id
        )

        return success(result)

    except (
        ValueError,
        ManifestError,
        BatchError,
        PipelineError
    ) as exc:
        return failure(exc)


@app.errorhandler(404)
def not_found(error):
    return failure(
        "API অথবা Page পাওয়া যায়নি।",
        404
    )


@app.errorhandler(413)
def file_too_large(error):
    return failure(
        "আপলোড করা ফাইলের আকার ২০ MB-এর বেশি।",
        413
    )


@app.errorhandler(500)
def internal_error(error):
    return failure(
        "Server-এ অভ্যন্তরীণ সমস্যা হয়েছে।",
        500
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8765,
        debug=False
    )

