from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]

DATA = json.loads(
    (ROOT / "benchmark" / "benchmark_data.json").read_text()
)


def get_candidate():
    return DATA["candidate"]


def get_claims():
    return DATA["claims"]


def get_python_claim():
    return next(
        claim for claim in DATA["claims"]
        if claim["claim_key"] == "python"
    )


def get_update_target():
    return {
        "claim_value": "Intermediate",
        "status": "PENDING"
    }


def get_duplicate_claim():
    original = get_python_claim()

    return {
        **original,
        "claim_id": "BENCH-CLM-PY-DUP"
    }