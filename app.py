#!/usr/bin/env python3
"""
Festival Planning System — Python Backend
Problem Statement 11: The Festival with a Circular Plan
Domain: Graph Dependencies and Grouped Scheduling

Zero external dependencies (Python 3 Standard Library only).
Run: python app.py
Then open http://127.0.0.1:8000 (or open festival_planner.html directly).
"""

import json
import os
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, HTTPServer
import random


def find_cycle(nodes, adj):
    """Find a directed cycle in a graph using DFS. Returns list of nodes forming the cycle or None."""
    state = {n: 0 for n in nodes}  # 0=unvisited, 1=visiting, 2=visited
    parent = {}

    for start in nodes:
        if state[start] != 0:
            continue
        stack = [(start, iter(adj.get(start, [])))]
        state[start] = 1
        while stack:
            u, it = stack[-1]
            try:
                v = next(it)
                if state.get(v, 0) == 0:
                    state[v] = 1
                    parent[v] = u
                    stack.append((v, iter(adj.get(v, []))))
                elif state.get(v, 0) == 1:
                    # Cycle found: reconstruct from v back to v
                    cycle = [v]
                    curr = u
                    while curr != v and curr in parent:
                        cycle.append(curr)
                        curr = parent[curr]
                    cycle.append(v)
                    cycle.reverse()
                    return cycle
            except StopIteration:
                state[u] = 2
                stack.pop()
    return None


def topo_sort_kahn(nodes, adj):
    """Run Kahn's topological sort algorithm. Returns (order, is_valid)."""
    in_degree = {n: 0 for n in nodes}
    for u in nodes:
        for v in adj.get(u, []):
            if v in in_degree:
                in_degree[v] += 1

    queue = deque(sorted([n for n in nodes if in_degree[n] == 0]))
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)
        for v in sorted(adj.get(u, [])):
            if v in in_degree:
                in_degree[v] -= 1
                if in_degree[v] == 0:
                    queue.append(v)

    return order, len(order) == len(nodes)


def solve_festival_plan(tasks, dependencies):
    """
    Solve the Grouped Topological Sort problem.

    Args:
        tasks: list of dicts [{"id": "S1", "department": "Sound"}, ...]
               (empty department is treated as a one-task department)
        dependencies: list of [prereq, dependent] or {"from": prereq, "to": dependent}

    Returns:
        dict with status ("VALID" or "IMPOSSIBLE"), order, grouped_blocks, witness, stats, etc.
    """
    t0 = time.perf_counter()

    if not tasks:
        return {
            "status": "VALID",
            "order": [],
            "grouped_blocks": [],
            "department_order": [],
            "message": "No tasks provided.",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
            "engine": "Python Backend",
        }

    # Normalize tasks and handle unassigned tasks as one-task groups (Optional Extension)
    task_to_dept = {}
    dept_tasks = defaultdict(list)
    seen_tasks = set()

    for t in tasks:
        tid = str(t.get("id", "")).strip()
        if not tid or tid in seen_tasks:
            continue
        seen_tasks.add(tid)
        dept = str(t.get("department", "")).strip()
        if not dept:
            dept = f"Solo ({tid})"
        task_to_dept[tid] = dept
        dept_tasks[dept].append(tid)

    all_depts = list(dept_tasks.keys())

    # Parse dependencies and check self-loops
    within_adj = defaultdict(lambda: defaultdict(set))
    dept_adj = defaultdict(set)
    cross_edges = defaultdict(list)  # (dept_u, dept_v) -> list of "u -> v"
    valid_deps = []
    prereq_map = defaultdict(list)

    for dep in dependencies:
        if isinstance(dep, dict):
            u = str(dep.get("from", "")).strip()
            v = str(dep.get("to", "")).strip()
        else:
            u, v = str(dep[0]).strip(), str(dep[1]).strip()

        if u not in task_to_dept or v not in task_to_dept:
            continue

        if u == v:
            return {
                "status": "IMPOSSIBLE",
                "reason": "Self-dependency detected",
                "conflict_type": "TASK_CYCLE",
                "witness": {
                    "type": "Self-Loop",
                    "cycle": [u, u],
                    "details": f"Task '{u}' cannot depend on itself.",
                },
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
                "engine": "Python Backend",
            }

        valid_deps.append((u, v))
        prereq_map[v].append(u)
        du, dv = task_to_dept[u], task_to_dept[v]
        if du == dv:
            within_adj[du][u].add(v)
        else:
            dept_adj[du].add(dv)
            cross_edges[(du, dv)].append(f"{u} -> {v}")

    # Step 1: Topological sort on Departments (Group-level)
    dept_adj_lists = {d: list(dept_adj.get(d, set())) for d in all_depts}
    dept_order, dept_ok = topo_sort_kahn(all_depts, dept_adj_lists)

    if not dept_ok:
        cycle = find_cycle(all_depts, dept_adj_lists) or []
        trigger_edges = []
        for i in range(len(cycle) - 1):
            d1, d2 = cycle[i], cycle[i + 1]
            edges = cross_edges.get((d1, d2), [])
            if edges:
                trigger_edges.append(f"{d1} -> {d2} via {', '.join(edges[:3])}")
        return {
            "status": "IMPOSSIBLE",
            "reason": "Group-level conflict: circular dependency between departments prevents keeping department tasks together.",
            "conflict_type": "GROUP_CONFLICT",
            "witness": {
                "type": "Department Cycle",
                "cycle": cycle,
                "edges": trigger_edges,
                "details": " -> ".join(cycle) if cycle else "Cyclic department constraints",
            },
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
            "engine": "Python Backend",
        }

    # Step 2: Topological sort within each Department
    final_order = []
    grouped_blocks = []

    for dept in dept_order:
        d_tasks = dept_tasks[dept]
        d_adj = {t: list(within_adj[dept].get(t, set())) for t in d_tasks}
        t_order, t_ok = topo_sort_kahn(d_tasks, d_adj)

        if not t_ok:
            cycle = find_cycle(d_tasks, d_adj) or []
            return {
                "status": "IMPOSSIBLE",
                "reason": f"Task-level cycle detected inside department '{dept}'.",
                "conflict_type": "TASK_CYCLE",
                "witness": {
                    "type": f"Within-Department Task Cycle ({dept})",
                    "cycle": cycle,
                    "details": " -> ".join(cycle) if cycle else f"Cyclic tasks in {dept}",
                },
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
                "engine": "Python Backend",
            }

        block_items = []
        for tid in t_order:
            item = {
                "step": len(final_order) + 1,
                "id": tid,
                "department": dept,
                "prerequisites": sorted(set(prereq_map.get(tid, []))),
            }
            final_order.append(item)
            block_items.append(item)

        grouped_blocks.append({
            "department": dept,
            "tasks": block_items,
        })

    # Step 3: Post-verify correctness (defensive check)
    pos = {item["id"]: idx for idx, item in enumerate(final_order)}
    for u, v in valid_deps:
        if pos[u] >= pos[v]:
            return {
                "status": "IMPOSSIBLE",
                "reason": "Verification failed.",
                "conflict_type": "INTERNAL",
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
                "engine": "Python Backend",
            }

    return {
        "status": "VALID",
        "order": final_order,
        "order_ids": [item["id"] for item in final_order],
        "grouped_blocks": grouped_blocks,
        "department_order": dept_order,
        "stats": {
            "tasks": len(final_order),
            "departments": len(all_depts),
            "dependencies": len(valid_deps),
        },
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
        "engine": "Python Backend",
    }


def verify_schedule_validity(tasks, dependencies, result):
    """Helper used by automated tests to confirm a VALID result obeys all rules."""
    if result.get("status") != "VALID":
        return False, "Status is not VALID"

    order = result.get("order", [])
    task_map = {
        t["id"]: (t.get("department") or f"Solo ({t['id']})") for t in tasks
    }
    if len(order) != len(task_map):
        return False, "Missing or extra tasks in schedule"

    pos = {item["id"]: i for i, item in enumerate(order)}
    # Rule 1: Every prerequisite comes before dependent
    for dep in dependencies:
        u, v = (dep["from"], dep["to"]) if isinstance(dep, dict) else (dep[0], dep[1])
        if pos[u] >= pos[v]:
            return False, f"Prerequisite violated: {u} must precede {v}"

    # Rule 2: Contiguous department blocks
    seen_depts = set()
    prev_dept = None
    for item in order:
        d = item["department"]
        if d != prev_dept:
            if d in seen_depts:
                return False, f"Department '{d}' is split into multiple blocks"
            seen_depts.add(d)
            prev_dept = d

    return True, "All constraints verified"


def run_test_suite():
    """Run Deliverable 4: Tests covering task cycles, group-level conflicts, edge cases, and scale limits."""
    tests = []

    # Test 1: Illustrative Example from Problem Statement
    t1_tasks = [
        {"id": "S1", "department": "Sound"},
        {"id": "S2", "department": "Sound"},
        {"id": "L1", "department": "Lights"},
        {"id": "L2", "department": "Lights"},
        {"id": "P", "department": "Prep"},
    ]
    t1_deps = [["P", "S1"], ["S1", "S2"], ["S2", "L1"], ["L1", "L2"]]
    tests.append(("Illustrative Example (Problem Statement)", t1_tasks, t1_deps, "VALID"))

    # Test 2: Single-task departments & tasks without prerequisites
    t2_tasks = [
        {"id": "A", "department": "Stage"},
        {"id": "B", "department": "Security"},
        {"id": "C", "department": "Catering"},
    ]
    t2_deps = []
    tests.append(("Single-Task Depts & Independent Tasks", t2_tasks, t2_deps, "VALID"))

    # Test 3: Unassigned tasks treated as one-task groups (Optional Extension)
    t3_tasks = [
        {"id": "T1", "department": "Sound"},
        {"id": "T2", "department": "Sound"},
        {"id": "IND1", "department": ""},
    ]
    t3_deps = [["T1", "IND1"], ["IND1", "T2"]]
    # Note: T1 -> IND1 -> T2 forces Sound -> Solo(IND1) -> Sound, which is IMPOSSIBLE!
    tests.append(("Unassigned Task Splitting a Dept (Group Conflict)", t3_tasks, t3_deps, "IMPOSSIBLE"))

    # Test 4: Within-Department Task Cycle
    t4_tasks = [
        {"id": "S1", "department": "Sound"},
        {"id": "S2", "department": "Sound"},
        {"id": "S3", "department": "Sound"},
        {"id": "L1", "department": "Lights"},
    ]
    t4_deps = [["S1", "S2"], ["S2", "S3"], ["S3", "S1"], ["S1", "L1"]]
    tests.append(("Within-Department Task Cycle", t4_tasks, t4_deps, "IMPOSSIBLE"))

    # Test 5: Self-Loop Dependency
    t5_tasks = [{"id": "P1", "department": "Prep"}]
    t5_deps = [["P1", "P1"]]
    tests.append(("Self-Loop Dependency", t5_tasks, t5_deps, "IMPOSSIBLE"))

    # Test 6: Cross-Department Group-Level Conflict (Locally Acyclic, Globally Impossible)
    t6_tasks = [
        {"id": "S1", "department": "Sound"},
        {"id": "S2", "department": "Sound"},
        {"id": "L1", "department": "Lights"},
        {"id": "L2", "department": "Lights"},
    ]
    t6_deps = [["S1", "L1"], ["L2", "S2"]]
    tests.append(("Group-Level Conflict (Acyclic Tasks, Cyclic Depts)", t6_tasks, t6_deps, "IMPOSSIBLE"))

    # Test 7: Complex Multi-Department DAG (Within + Cross Dependencies)
    t7_tasks = [
        {"id": "P1", "department": "Prep"},
        {"id": "P2", "department": "Prep"},
        {"id": "S1", "department": "Sound"},
        {"id": "S2", "department": "Sound"},
        {"id": "L1", "department": "Lights"},
        {"id": "L2", "department": "Lights"},
        {"id": "M1", "department": "Media"},
        {"id": "M2", "department": "Media"},
    ]
    t7_deps = [
        ["P1", "P2"],
        ["P2", "S1"],
        ["P1", "L1"],
        ["S1", "S2"],
        ["L1", "L2"],
        ["S2", "M1"],
        ["L2", "M1"],
        ["M1", "M2"],
    ]
    tests.append(("Complex Diamond Multi-Dept Plan", t7_tasks, t7_deps, "VALID"))

    # Test 8: Max Scope Stress Test (300 tasks, 600 dependencies, 15 departments)
    rng = random.Random(42)
    t8_tasks = []
    depts = [f"Dept_{i+1}" for i in range(15)]
    dept_buckets = {d: [] for d in depts}
    for i in range(300):
        d = depts[i // 20]
        tid = f"T{i+1:03d}"
        t8_tasks.append({"id": tid, "department": d})
        dept_buckets[d].append(tid)
    t8_deps = []
    # Add 300 within-dept forward edges + 300 cross-dept forward edges (guaranteed DAG)
    for d_idx, d in enumerate(depts):
        bucket = dept_buckets[d]
        for j in range(len(bucket) - 1):
            t8_deps.append([bucket[j], bucket[j + 1]])
    while len(t8_deps) < 600:
        d1 = rng.randint(0, 13)
        d2 = rng.randint(d1 + 1, 14)
        u = rng.choice(dept_buckets[depts[d1]])
        v = rng.choice(dept_buckets[depts[d2]])
        t8_deps.append([u, v])
    tests.append(("Max Scope Stress Test (300 tasks, 600 deps, 15 depts)", t8_tasks, t8_deps, "VALID"))

    results = []
    passed = 0
    for name, tasks, deps, expected in tests:
        res = solve_festival_plan(tasks, deps)
        actual = res["status"]
        ok = actual == expected
        detail = res.get("witness", {}).get("details", "") if actual == "IMPOSSIBLE" else f"{len(res.get('order', []))} tasks scheduled"
        if ok and expected == "VALID":
            valid_ok, msg = verify_schedule_validity(tasks, deps, res)
            if not valid_ok:
                ok = False
                detail = msg
        if ok:
            passed += 1
        results.append({
            "name": name,
            "expected": expected,
            "actual": actual,
            "passed": ok,
            "detail": detail,
            "elapsed_ms": res.get("elapsed_ms", 0),
        })

    return {
        "total": len(tests),
        "passed": passed,
        "failed": len(tests) - passed,
        "results": results,
        "engine": "Python Backend",
    }


class FestivalHandler(BaseHTTPRequestHandler):
    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == "/api/health":
            self._send_json({"status": "ok", "engine": "Python 3 Standard Library Backend"})
        elif self.path == "/api/tests":
            self._send_json(run_test_suite())
        elif self.path in ("/", "/index.html", "/festival_planner.html"):
            html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "festival_planner.html")
            if os.path.exists(html_path):
                with open(html_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self._send_json({"error": "festival_planner.html not found in the same folder as app.py"}, 404)
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        if self.path == "/api/solve":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
                tasks = payload.get("tasks", [])
                dependencies = payload.get("dependencies", [])
                result = solve_festival_plan(tasks, dependencies)
                self._send_json(result)
            except Exception as e:
                self._send_json({"error": str(e)}, 400)
        else:
            self._send_json({"error": "Not found"}, 404)

    def log_message(self, format, *args):
        print(f"[FestivalServer] {self.address_string()} - {format % args}")


def main():
    host = "127.0.0.1"
    port = 8000
    server = HTTPServer((host, port), FestivalHandler)
    print("=" * 60)
    print("  Festival Planning System — Python Backend Running")
    print(f"  Open in browser: http://{host}:{port}")
    print("  (Or open festival_planner.html directly — CORS enabled)")
    print("  Press Ctrl+C to stop.")
    print("=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
