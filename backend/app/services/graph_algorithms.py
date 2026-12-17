"""
Deterministic Academic Knowledge Graph Validation & Path Ordering Algorithms (Phase 10).

Responsibilities:
1. Validate relationship types, node existence, and self-loop prevention.
2. Check directed prerequisite subgraphs strictly for invalid cycles (`prerequisite_of`, `builds_upon`)
   while permitting associative concept cycles (`related_to`, `applies_to`, `explained_by`).
3. Progressive BFS neighborhood extraction for large curricula.
4. Topological Learning Path ordering combining prerequisite dependencies, topic difficulty,
   Digital Learning Twin evidence, completion state, and upcoming exam urgency.

Algorithm Version: 10.0.0
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any, Dict, List, Optional, Set, Tuple

GRAPH_ALGORITHM_VERSION = "10.0.0"

DIRECTED_PREREQUISITE_TYPES = {"prerequisite_of", "builds_upon"}


def normalize_prerequisite_edge(
    source_id: int, target_id: int, relationship_type: str
) -> Optional[Tuple[int, int]]:
    """
    Normalizes prerequisite direction to (required_prerequisite_node_id -> dependent_node_id).
    - `A prerequisite_of B`: study A before B  -> (A, B)
    - `B builds_upon A`: B depends on A       -> (A, B)
    Returns None for non-prerequisite relationships.
    """
    if relationship_type == "prerequisite_of":
        return (source_id, target_id)
    if relationship_type == "builds_upon":
        return (target_id, source_id)
    return None


def would_prerequisite_edge_create_cycle(
    existing_prereq_edges: List[Tuple[int, int]],
    candidate_prereq_id: int,
    candidate_dependent_id: int,
) -> Tuple[bool, List[int]]:
    """
    Detects whether adding directed edge (candidate_prereq_id -> candidate_dependent_id)
    introduces a cycle into the prerequisite dependency DAG.
    Returns (has_cycle, cycle_path_ids).
    """
    if candidate_prereq_id == candidate_dependent_id:
        return True, [candidate_prereq_id, candidate_dependent_id]

    adj: Dict[int, List[int]] = defaultdict(list)
    for u, v in existing_prereq_edges:
        if u != v:
            adj[u].append(v)

    # A cycle forms iff candidate_prereq_id is reachable starting from candidate_dependent_id
    queue: deque[int] = deque([candidate_dependent_id])
    parent: Dict[int, Optional[int]] = {candidate_dependent_id: None}
    while queue:
        curr = queue.popleft()
        if curr == candidate_prereq_id:
            # Reconstruct path
            path = [curr]
            p = parent[curr]
            while p is not None:
                path.append(p)
                p = parent[p]
            path.reverse()
            path.append(candidate_dependent_id)
            return True, path
        for nxt in adj.get(curr, []):
            if nxt not in parent:
                parent[nxt] = curr
                queue.append(nxt)

    return False, []


def detect_prerequisite_cycles(prereq_edges: List[Tuple[int, int]]) -> List[List[int]]:
    """
    Finds strongly connected / cyclic chains in an existing prerequisite graph via DFS color marking.
    Used when diagnosing or sanitizing imported/legacy topic_prerequisites or suggested edges.
    """
    adj: Dict[int, List[int]] = defaultdict(list)
    nodes: Set[int] = set()
    for u, v in prereq_edges:
        nodes.add(u)
        nodes.add(v)
        adj[u].append(v)

    color: Dict[int, int] = {n: 0 for n in nodes}  # 0=white, 1=gray, 2=black
    stack: List[int] = []
    cycles: List[List[int]] = []
    seen_sets: Set[frozenset[int]] = set()

    def dfs(u: int) -> None:
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            if color.get(v, 0) == 1:
                idx = stack.index(v)
                cyc = stack[idx:] + [v]
                sig = frozenset(cyc)
                if sig not in seen_sets:
                    seen_sets.add(sig)
                    cycles.append(cyc)
            elif color.get(v, 0) == 0:
                dfs(v)
        stack.pop()
        color[u] = 2

    for n in sorted(nodes):
        if color[n] == 0:
            dfs(n)
    return cycles


def extract_neighborhood_subgraph(
    all_node_ids: Set[int],
    edges: List[Tuple[int, int]],
    center_node_id: Optional[int] = None,
    depth: int = 2,
    max_nodes: int = 60,
) -> Set[int]:
    """
    Progressive graph exploration: returns up to `max_nodes` reachable within `depth` hops
    around `center_node_id` (or deterministic high-degree / root nodes when unfiltered).
    """
    if not all_node_ids:
        return set()
    if len(all_node_ids) <= max_nodes and center_node_id is None:
        return set(all_node_ids)

    undirected: Dict[int, List[int]] = defaultdict(list)
    for u, v in edges:
        undirected[u].append(v)
        undirected[v].append(u)

    if center_node_id is None or center_node_id not in all_node_ids:
        # Pick highest-degree anchor nodes deterministically
        ranked = sorted(all_node_ids, key=lambda nid: (-len(undirected.get(nid, [])), nid))
        chosen: Set[int] = set()
        for seed in ranked:
            if len(chosen) >= max_nodes:
                break
            chosen.add(seed)
            for nb in undirected.get(seed, []):
                if len(chosen) >= max_nodes:
                    break
                chosen.add(nb)
        return chosen

    visited: Set[int] = {center_node_id}
    queue: deque[Tuple[int, int]] = deque([(center_node_id, 0)])
    while queue and len(visited) < max_nodes:
        curr, d = queue.popleft()
        if d >= depth:
            continue
        for nb in sorted(undirected.get(curr, [])):
            if nb not in visited:
                visited.add(nb)
                if len(visited) >= max_nodes:
                    break
                queue.append((nb, d + 1))
    return visited


def build_topological_learning_path(
    *,
    topic_nodes: List[Dict[str, Any]],
    prereq_edges: List[Tuple[int, int]],
    target_topic_node_id: Optional[int] = None,
    include_completed: bool = False,
) -> Dict[str, Any]:
    """
    Deterministic Kahn's topological ordering for Intelligent Learning Paths.

    Each entry in `topic_nodes`:
      {
        "node_id": int,
        "topic_id": int,
        "title": str,
        "subject_id": int,
        "subject_name": str,
        "unit_number": int,
        "order_index": int,
        "difficulty": str,
        "estimated_minutes": int,
        "is_completed": bool,
        "learning_state": str,         # from Learning Twin
        "evidence_confidence": str,
        "priority_score": float,
        "missing_prereq_titles": List[str],
      }
    `prereq_edges`: list of normalized (prerequisite_node_id, dependent_node_id) pairs
    coming ONLY from confirmed syllabus / verified documents / student-approved relationships
    (unapproved AI suggestions are never blindly treated as verified prerequisites).
    """
    node_map: Dict[int, Dict[str, Any]] = {n["node_id"]: dict(n) for n in topic_nodes}
    if not node_map:
        return {
            "ordered_steps": [],
            "cycles_detected": [],
            "warnings": ["No topics match the selected academic scope."],
            "total_estimated_minutes": 0,
        }

    # Filter to ancestor closure + target when focusing on a specific topic goal
    active_ids: Set[int]
    reverse_adj: Dict[int, List[int]] = defaultdict(list)
    for prereq_id, dep_id in prereq_edges:
        if prereq_id in node_map and dep_id in node_map and prereq_id != dep_id:
            reverse_adj[dep_id].append(prereq_id)

    if target_topic_node_id is not None and target_topic_node_id in node_map:
        active_ids = {target_topic_node_id}
        q: deque[int] = deque([target_topic_node_id])
        while q:
            curr = q.popleft()
            for req in reverse_adj.get(curr, []):
                if req not in active_ids:
                    active_ids.add(req)
                    q.append(req)
    else:
        active_ids = set(node_map.keys())

    # Detect any prerequisite cycles safely
    active_edges = [
        (u, v) for u, v in prereq_edges if u in active_ids and v in active_ids and u != v
    ]
    raw_cycles = detect_prerequisite_cycles(active_edges)
    cycle_edge_skip: Set[Tuple[int, int]] = set()
    cycle_warnings: List[List[str]] = []
    warnings: List[str] = []

    if raw_cycles:
        for cyc in raw_cycles:
            cycle_warnings.append([node_map[nid]["title"] for nid in cyc if nid in node_map])
            if len(cyc) >= 2:
                # Break back-edge deterministically for traversal while reporting clearly
                cycle_edge_skip.add((cyc[-2], cyc[-1]))
        warnings.append(
            f"Detected {len(raw_cycles)} circular prerequisite chain(s); broke back-edges deterministically and flagged for review."
        )

    clean_edges = [e for e in active_edges if e not in cycle_edge_skip]
    in_deg: Dict[int, int] = {nid: 0 for nid in active_ids}
    adj: Dict[int, List[int]] = defaultdict(list)
    prereqs_of: Dict[int, List[int]] = defaultdict(list)

    seen_pairs: Set[Tuple[int, int]] = set()
    for u, v in clean_edges:
        if (u, v) not in seen_pairs:
            seen_pairs.add((u, v))
            adj[u].append(v)
            prereqs_of[v].append(u)
            in_deg[v] += 1

    ready = [nid for nid, d in in_deg.items() if d == 0]
    ordered_ids: List[int] = []

    diff_rank = {"easy": 0, "medium": 1, "hard": 2, "very_hard": 3}

    while ready:
        # Completed prerequisites / lower difficulty / higher urgency first
        ready.sort(
            key=lambda nid: (
                0 if node_map[nid].get("is_completed") else 1,
                -float(node_map[nid].get("priority_score", 0.0)),
                diff_rank.get(str(node_map[nid].get("difficulty", "medium")), 1),
                int(node_map[nid].get("unit_number", 1)),
                int(node_map[nid].get("order_index", 0)),
                nid,
            )
        )
        curr = ready.pop(0)
        ordered_ids.append(curr)
        for nxt in adj.get(curr, []):
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                ready.append(nxt)

    # Append any unreachable nodes cleanly
    remaining = sorted(active_ids - set(ordered_ids))
    if remaining:
        ordered_ids.extend(remaining)

    steps: List[Dict[str, Any]] = []
    total_minutes = 0
    disconnected_count = 0
    step_num = 1

    for nid in ordered_ids:
        item = node_map[nid]
        if item.get("is_completed") and not include_completed:
            continue

        req_ids = prereqs_of.get(nid, [])
        req_titles = [node_map[r]["title"] for r in req_ids if r in node_map]
        incomplete_reqs = [node_map[r]["title"] for r in req_ids if r in node_map and not node_map[r].get("is_completed")]
        missing_external = item.get("missing_prereq_titles") or []
        if not req_ids and not adj.get(nid):
            disconnected_count += 1

        reason_parts: List[str] = []
        if incomplete_reqs:
            reason_parts.append(f"Scheduled after prerequisite(s): {', '.join(incomplete_reqs[:3])}.")
        elif req_titles:
            reason_parts.append(f"Prerequisite(s) satisfied: {', '.join(req_titles[:3])}.")
        elif target_topic_node_id == nid:
            reason_parts.append("Selected target learning goal.")
        else:
            reason_parts.append("No blocking prerequisites; ordered by syllabus sequence & exam priority.")

        lstate = item.get("learning_state", "Not Started")
        if lstate == "Needs Practice":
            reason_parts.append("Learning Twin indicates additional practice needed based on recorded assessments.")
        elif lstate in ("Not Started", "Learning", "Insufficient Evidence"):
            reason_parts.append(f"Current learning state: {lstate}.")

        if missing_external:
            reason_parts.append(f"Unlinked prerequisite reference(s) outside scope: {', '.join(missing_external[:2])}.")

        est_mins = max(15, int(item.get("estimated_minutes") or 45))
        total_minutes += est_mins
        steps.append(
            {
                "step_order": step_num,
                "node_id": nid,
                "topic_id": item["topic_id"],
                "title": item["title"],
                "subject_id": item.get("subject_id"),
                "subject_name": item.get("subject_name", ""),
                "unit_number": item.get("unit_number", 1),
                "difficulty": item.get("difficulty", "medium"),
                "estimated_minutes": est_mins,
                "is_completed": bool(item.get("is_completed", False)),
                "learning_state": lstate,
                "evidence_confidence": item.get("evidence_confidence", "Insufficient evidence"),
                "prerequisite_titles": req_titles,
                "incomplete_prerequisite_titles": incomplete_reqs,
                "reason": " ".join(reason_parts),
            }
        )
        step_num += 1

    if disconnected_count > 0 and len(steps) > 1:
        warnings.append(
            f"{disconnected_count} topic(s) have no declared prerequisite links yet and were ordered by unit/priority."
        )
    if not steps:
        warnings.append("All topics in this goal are already marked complete.")

    return {
        "ordered_steps": steps,
        "cycles_detected": cycle_warnings,
        "warnings": warnings,
        "total_estimated_minutes": total_minutes,
    }
