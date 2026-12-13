#!/usr/bin/env python3
"""Read-only Orca agent-session capacity preflight; never starts or stops agents."""
import argparse
import json
import subprocess


def check(agent_rows, target, additional, workspace_agent_rows=()):
    """Count agent sessions, not ordinary shells restored with a worktree.

    `agent_rows` comes from `orca-ide agent list`; `workspace_agent_rows` is
    flattened from `worktree ps` and catches a newly launched CLI before it
    reports an Orca session ID. Plain terminal-list rows are never counted.
    """
    project_id = target.split("::", 1)[0]
    scoped = [r for r in agent_rows if r.get("worktreeId", "").split("::", 1)[0] == project_id]
    identities = {
        r.get("orcaSessionId") or r.get("address") or r.get("paneKey") or f"agent-row:{i}"
        for i, r in enumerate(scoped)
    }
    for row in workspace_agent_rows:
        if row.get("worktreeId", "").split("::", 1)[0] != project_id:
            continue
        identity = row.get("orcaSessionId") or row.get("address") or row.get("paneKey")
        if identity is None or identity not in identities:
            scoped.append(row)
            identities.add(identity or f"workspace-agent-row:{len(identities)}")
    counts = {}
    for row in scoped:
        key = row.get("worktreeId") or f"{project_id}::<unknown-worktree>"
        counts[key] = counts.get(key, 0) + 1
    projected = counts.get(target, 0) + additional
    return {"allowed": projected <= 1 and sum(counts.values()) + additional <= 3
            and all(n <= 1 for n in counts.values()),
            "counts": counts, "projected_target": projected,
            "projected_project": sum(counts.values()) + additional,
            "unknown_counts_as_occupied": True,
            "counted_entity": "Orca agent sessions; ordinary shell terminals excluded"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree")
    parser.add_argument("--additional", type=int, choices=(0, 1), default=1)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        assert check([], "p::a", 1)["allowed"]
        assert not check([{"worktreeId": "p::a", "orcaSessionId": "s1"}], "p::a", 1)["allowed"]
        assert check([{"worktreeId": "p::a", "orcaSessionId": "s1"},
                      {"worktreeId": "p::b", "orcaSessionId": "s2"}], "p::c", 1)["allowed"]
        assert not check([{"worktreeId": f"p::{x}", "orcaSessionId": x} for x in "abc"], "p::d", 1)["allowed"]
        assert not check([{"worktreeId": "p::a"}], "p::a", 1)["allowed"]  # unknown identity is occupied
        assert check([{"worktreeId": "p::a", "orcaSessionId": "s1"}], "p::a", 0,
                     [{"worktreeId": "p::a", "orcaSessionId": "s1"}])["projected_target"] == 1
        assert check([], "p::a", 1, [])["counted_entity"].startswith("Orca agent sessions")
        print("7 Agent-session capacity boundary checks passed")
        return 0
    if not args.worktree:
        parser.error("--worktree is required")
    agents_result = subprocess.run(["orca-ide", "agent", "list", "--json"], capture_output=True, text=True)
    worktrees_result = subprocess.run(["orca-ide", "worktree", "ps", "--json"], capture_output=True, text=True)
    if agents_result.returncode or worktrees_result.returncode:
        print(json.dumps({"allowed": False, "reason": "ORCA_CENSUS_UNAVAILABLE",
                          "agent_stderr": agents_result.stderr[-1000:],
                          "worktree_stderr": worktrees_result.stderr[-1000:]}))
        return 2
    try:
        agents_doc = json.loads(agents_result.stdout)["result"]
        worktrees_doc = json.loads(worktrees_result.stdout)["result"]
        agent_rows = agents_doc["agents"]
        worktrees = worktrees_doc["worktrees"]
        assert isinstance(agent_rows, list) and isinstance(worktrees, list)
        if agents_doc.get("truncated") or worktrees_doc.get("truncated"):
            raise ValueError("ORCA_CENSUS_TRUNCATED")
        if agents_doc.get("hostScope", {}).get("omittedHostIds") or worktrees_doc.get("hostScope", {}).get("omittedHostIds"):
            raise ValueError("ORCA_HOSTS_OMITTED")
        workspace_agent_rows = []
        for worktree in worktrees:
            for agent in worktree.get("agents", []):
                workspace_agent_rows.append({**agent, "worktreeId": worktree.get("worktreeId")})
        decision = check(agent_rows, args.worktree.removeprefix("id:"), args.additional,
                         workspace_agent_rows)
    except (ValueError, KeyError, TypeError, AssertionError):
        print(json.dumps({"allowed": False, "reason": "ORCA_CENSUS_INVALID"}))
        return 2
    print(json.dumps(decision, ensure_ascii=False, indent=2))
    return 0 if decision["allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
