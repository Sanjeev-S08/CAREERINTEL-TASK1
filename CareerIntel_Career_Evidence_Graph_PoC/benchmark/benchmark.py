from pathlib import Path
import json
import statistics
import time

from common_operations import (
    get_candidate,
    get_claims,
    get_python_claim,
    get_update_target,
    get_duplicate_claim,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmark" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)


def main():
    print("CareerIntel Benchmark")
    print("=" * 40)

    print("Candidate:", get_candidate())
    print("Claims loaded:", len(get_claims()))
    print("Python claim:", get_python_claim())
    print("Update target:", get_update_target())
    print("Duplicate test:", get_duplicate_claim())

    output = {
        "dataset": "BENCH-001",
        "claim_count": len(get_claims()),
        "technologies": ["PostgreSQL", "Neo4j", "NetworkX"],
        "status": "INITIALIZED",
    }

    output_path = RESULTS / "benchmark_status.json"
    output_path.write_text(json.dumps(output, indent=2))

    print("\nBenchmark initialized successfully.")


if __name__ == "__main__":
    main()
