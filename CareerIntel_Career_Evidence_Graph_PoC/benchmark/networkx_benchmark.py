import json
import time
import statistics
import networkx as nx

from benchmark.common_operations import (
    get_candidate,
    get_claims,
    get_python_claim,
    get_update_target,
    get_duplicate_claim,
)

def build_graph():
    graph = nx.DiGraph()
    candidate = get_candidate()
    candidate_id = candidate["candidate_id"]

    graph.add_node(candidate_id, node_type="CANDIDATE")

    for claim in get_claims():
        graph.add_node(
            claim["claim_id"],
            node_type="CLAIM",
            **claim
        )
        graph.add_edge(
            candidate_id,
            claim["claim_id"],
            relation="HAS_CLAIM"
        )

    return graph


def insert_claims():
    return build_graph()


def retrieve_python(graph):
    return graph.nodes[get_python_claim()["claim_id"]]


def update_python(graph):
    claim_id = get_python_claim()["claim_id"]
    target = get_update_target()

    graph.nodes[claim_id].update(target)
    graph.nodes[claim_id]["version"] = 2

    return graph.nodes[claim_id]


def prevent_duplicate(graph):
    duplicate = get_duplicate_claim()
    candidate_id = get_candidate()["candidate_id"]

    existing = [
        node for node, data in graph.nodes(data=True)
        if data.get("claim_key") == duplicate["claim_key"]
    ]

    if existing:
        return False

    graph.add_node(duplicate["claim_id"], **duplicate)
    graph.add_edge(candidate_id, duplicate["claim_id"])
    return True


def measure(operation, repeats=5):
    timings = []

    for _ in range(repeats):
        start = time.perf_counter()
        operation()
        timings.append((time.perf_counter() - start) * 1000)

    return round(statistics.median(timings), 4)


def main():
    graph = insert_claims()

    retrieval = measure(lambda: retrieve_python(graph))
    update = measure(lambda: update_python(graph))
    duplicate_time = measure(lambda: prevent_duplicate(graph))
    duplicate_inserted = prevent_duplicate(graph)

    output = {
        "technology": "NetworkX",
        "candidate_id": get_candidate()["candidate_id"],
        "initial_claim_count": len(get_claims()),
        "final_claim_count": sum(
            1 for _, data in graph.nodes(data=True)
            if data.get("claim_type")
        ),
        "python_claim": retrieve_python(graph),
        "duplicate_inserted": duplicate_inserted,
        "operations": {
            "retrieve_median_ms": retrieval,
            "update_median_ms": update,
            "duplicate_check_median_ms": duplicate_time
        },
        "persistence": "In-memory only"
    }

    output_path = "benchmark/results/networkx_benchmark.json"

    with open(output_path, "w") as file:
        json.dump(output, file, indent=2)

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
