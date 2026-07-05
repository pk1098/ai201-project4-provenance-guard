import json
import uuid
from datetime import datetime, timezone

from detection import run_detection_pipeline
from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


app = Flask(__name__)
AUDIT_LOG_PATH = "audit_log.jsonl"
MAX_LOG_ENTRIES = 20


def current_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


def read_audit_entries():
    try:
        with open(AUDIT_LOG_PATH, "r", encoding="utf-8") as audit_log:
            return [json.loads(line) for line in audit_log if line.strip()]
    except FileNotFoundError:
        return []


def write_audit_entries(entries):
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as audit_log:
        for entry in entries:
            audit_log.write(json.dumps(entry) + "\n")


def get_log():
    return read_audit_entries()[-MAX_LOG_ENTRIES:]




limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)


@app.post("/submit")
@limiter.limit("10 per minute;100 per day")
def submit():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    creator_id = data.get("creator_id")
    content_text = data.get("content_text")

    if not creator_id:
        return jsonify({"error": "creator_id is required."}), 400

    if not content_text:
        return jsonify({"error": "content_text is required."}), 400

    content_id = str(uuid.uuid4())

    try:
        detection_result = run_detection_pipeline(content_text)
    except Exception as error:
        return jsonify({"error": "Detection pipeline failed.", "detail": str(error)}), 502

    response = {
        "content_id": content_id,
        "classification": detection_result["classification"],
        "confidence": detection_result["confidence"],
        "label": detection_result["label"],
        "status": "classified",
        "signals": detection_result["signals"],
    }

    audit_record = {
        "content_id": content_id,
        "creator_id": creator_id,
        "timestamp": current_timestamp(),
        "attribution": detection_result["classification"],
        "confidence": detection_result["confidence"],
        "llm_score": detection_result["signals"]["llm_score"],
        "stylometric_score": detection_result["signals"]["stylometric_score"],
        "combined_score": detection_result["confidence"],
        "status": "classified",
    }

    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as audit_log:
        audit_log.write(json.dumps(audit_record) + "\n")

    return jsonify(response), 200


@app.post("/appeal")
def appeal():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    content_id = data.get("content_id")
    reason = data.get("reason")

    if not content_id:
        return jsonify({"error": "content_id is required."}), 400

    if not reason:
        return jsonify({"error": "reason is required."}), 400

    entries = read_audit_entries()
    original_entry = None

    for entry in entries:
        if entry.get("content_id") == content_id and entry.get("status") == "classified":
            original_entry = entry.copy()
            entry["status"] = "under_review"
            entry["appeal_reason"] = reason
            entry["appeal_timestamp"] = current_timestamp()
            break

    if not original_entry:
        return jsonify({"error": "No classified submission found for content_id."}), 404

    appeal_record = {
        "event": "appeal_submitted",
        "content_id": content_id,
        "timestamp": current_timestamp(),
        "reason": reason,
        "status": "under_review",
        "original_classification": {
            "attribution": original_entry.get("attribution"),
            "confidence": original_entry.get("confidence"),
            "llm_score": original_entry.get("llm_score"),
            "stylometric_score": original_entry.get("stylometric_score"),
            "combined_score": original_entry.get("combined_score"),
            "status": original_entry.get("status"),
        },
    }

    entries.append(appeal_record)
    write_audit_entries(entries)

    return jsonify(
        {
            "content_id": content_id,
            "status": "under_review",
            "message": "Your appeal has been received and the content is now under review.",
        }
    ), 200


@app.get("/log")
def log():
    return jsonify({"entries": get_log()})


if __name__ == "__main__":
    app.run(debug=True)
