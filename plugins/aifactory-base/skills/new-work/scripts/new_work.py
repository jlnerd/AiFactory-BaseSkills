#!/usr/bin/env python3
"""Deterministic scan half of the `new-work` skill.

Collects every open issue in the given GitHub repositories, flags the ones no agent
can act on, spots the work already in flight, and clusters duplicate families so
one decision can cover many issues. The judgement half (categories, value,
greenfield ideas) is the skill's job, not this script's.

Subcommands
  scan       fetch issues/PRs/comments and write the scan JSON
  summary    print a human-readable digest of a scan JSON
  selftest   run the offline checks for the flag and cluster logic

Everything here is read-only: it never writes to GitHub.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

# ---------------------------------------------------------------------------
# GitHub access (REST only; `gh issue`/`gh pr` and GraphQL are refused here)
# ---------------------------------------------------------------------------


class GhError(RuntimeError):
    pass


def gh(path: str, *, params: str = "") -> Any:
    """GET one REST path through `gh api` and return parsed JSON."""
    url = f"{path}?{params}" if params else path
    proc = subprocess.run(
        ["gh", "api", "-H", "Accept: application/vnd.github+json", url],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise GhError(f"gh api {url}: {proc.stderr.strip()[:400]}")
    return json.loads(proc.stdout or "null")


def gh_paged(path: str, *, params: str = "", max_pages: int = 20) -> list[dict]:
    """Page a list endpoint explicitly (--paginate can stop silently)."""
    out: list[dict] = []
    for page in range(1, max_pages + 1):
        joined = f"{params}&per_page=100&page={page}" if params else f"per_page=100&page={page}"
        batch = gh(path, params=joined) or []
        if not isinstance(batch, list):
            break
        out.extend(batch)
        if len(batch) < 100:
            break
    return out


# ---------------------------------------------------------------------------
# Flags: why an issue is or is not work an agent can pick up now
# ---------------------------------------------------------------------------

# Each pattern is matched case-insensitively against the title, and (only where
# noted) the body. Title-only matching is deliberate: "billing" in a body hits
# plenty of workable issues.
NEEDS_YOU_TITLE = {
    "billing": r"\bbilling\b|spending limit|re-?run ci\b|after the billing block",
    "credentials": r"\b(api key|credential|token|oauth|live[- ]api|live api)\b",
    "paid_compute": r"\b(gpu|cuda|paid compute|a100|h100)\b",
    "other_platform": r"\b(macos|mac os|windows|xcode|real device|hardware)\b",
    "your_data": r"\bneeds? (the owner|a maintainer|data|measurements?)\b|measured (device|data)\b",
    "decision": r"\b(decide|decision|questioning|choose between|pick between)\b",
    "manual_step": r"\b(browser|sign in|log in|accept the|click)\b",
}

CONTAINER_TITLE = r"^\[wayfinder:(map|qa)\b|\bepic\b|^\[wayfinder:questioning\b|^\[wayfinder:prototype\b"

# A claim or report is recognised from the first line of the latest comment. A
# runner header whose stage is in REPORT_COMMENT means the runner has stopped.
RUNNER_HEADER = r"\*\*\[(?:run-(?:single|multi)-phase-issue|wayfinder)\]"
CLAIM_COMMENT = rf"{RUNNER_HEADER}|^claiming #\d+|\bclaimed\b"
REPORT_COMMENT = rf"^(?:{RUNNER_HEADER})?[\s*]*(?:done|partly done|blocked|update|reopened)\b"
BLOCKED_COMMENT = (
    r"(?:\*\*|\] )blocked\b|\bstill blocked\b|\bpartly done\b|\bdone \(partly\)|\bnot done\b|\bcould not\b"
)

FOLLOW_UP_RE = re.compile(r"^\[Follow-up:(?:([\w.-]+/[\w.-]+))?#(\d+)\]", re.I)
WAYFINDER_RE = re.compile(r"^\[wayfinder:([a-z]+):(\d+):P([0-3])\]")
CI_RERUN_RE = re.compile(r"re-?run ci .*(billing|main)|re-?run the ci|after the billing block", re.I)

THIN_BODY_CHARS = 80


@dataclass
class Issue:
    repo: str
    number: int
    title: str
    body: str
    url: str
    labels: list[str]
    created_at: str
    updated_at: str
    comments: int
    assignees: list[str]
    blocked_by: int
    sub_issues: int
    latest_comment: str = ""
    flags: list[str] = field(default_factory=list)
    reasons: dict[str, str] = field(default_factory=dict)
    cluster: str | None = None

    @property
    def ref(self) -> str:
        return f"{self.repo}#{self.number}"


def issue_from_api(repo: str, raw: dict) -> Issue:
    deps = raw.get("issue_dependencies_summary") or {}
    subs = raw.get("sub_issues_summary") or {}
    return Issue(
        repo=repo,
        number=raw["number"],
        title=raw.get("title") or "",
        body=raw.get("body") or "",
        url=raw.get("html_url") or "",
        labels=[lbl["name"] for lbl in raw.get("labels") or []],
        created_at=raw.get("created_at") or "",
        updated_at=raw.get("updated_at") or "",
        comments=raw.get("comments") or 0,
        assignees=[a["login"] for a in raw.get("assignees") or []],
        blocked_by=int(deps.get("blocked_by") or 0),
        sub_issues=int(subs.get("total") or 0),
    )


def flag_issue(issue: Issue, linked_prs: dict[str, list[dict]]) -> None:
    """Attach flags and human-readable reasons. Nothing is ever dropped."""
    title = issue.title
    low_title = title.lower()

    for name, pattern in NEEDS_YOU_TITLE.items():
        if re.search(pattern, low_title, re.I):
            issue.flags.append(f"needs_you:{name}")
            issue.reasons[f"needs_you:{name}"] = f"title matches {name}"

    if re.search(CONTAINER_TITLE, title, re.I):
        issue.flags.append("container")
        issue.reasons["container"] = "map, QA, epic or decision ticket, not a unit of work"

    if issue.blocked_by:
        issue.flags.append("blocked")
        issue.reasons["blocked"] = f"{issue.blocked_by} open blocking issue(s)"

    if issue.assignees:
        issue.flags.append("assigned")
        issue.reasons["assigned"] = "assigned to " + ", ".join(issue.assignees)

    prs = linked_prs.get(issue.ref) or []
    if prs:
        issue.flags.append("in_progress:pr")
        issue.reasons["in_progress:pr"] = "open PR " + ", ".join(
            f"#{p['number']}" for p in prs
        ) + " — finish the PR, do not restart"

    if issue.latest_comment:
        low_comment = issue.latest_comment.lower()
        head = low_comment.strip().split("\n", 1)[0]
        if re.search(CLAIM_COMMENT, head, re.I) and not re.search(REPORT_COMMENT, head, re.I):
            issue.flags.append("in_progress:claim")
            issue.reasons["in_progress:claim"] = "latest comment is a runner or wayfinder claim"
        if re.search(BLOCKED_COMMENT, low_comment, re.I):
            issue.flags.append("partly_done")
            issue.reasons["partly_done"] = "latest comment reports a blocker or partial work"

    if len(issue.body.strip()) < THIN_BODY_CHARS:
        issue.flags.append("thin")
        issue.reasons["thin"] = f"body under {THIN_BODY_CHARS} characters; needs questioning first"


def actionable(issue: Issue) -> bool:
    """True when an agent could start this issue today without the user."""
    blocking = ("needs_you:", "container", "blocked", "in_progress:")
    return not any(flag.startswith(blocking) for flag in issue.flags)


# ---------------------------------------------------------------------------
# Clustering: one decision should be able to cover a whole duplicate family
# ---------------------------------------------------------------------------


def cluster_issues(issues: Iterable[Issue]) -> dict[str, dict]:
    """Group issues into deterministic families, most specific key first.

    ci-rerun     the billing re-run family, across every repo
    wayfinder    one key per map, so a 81-ticket map is one card
    followup     the source pull request named in [Follow-up:#N]
    unclustered  left for the skill's model pass to theme by hand
    """
    clusters: dict[str, dict] = {}

    def add(key: str, kind: str, label: str, issue: Issue) -> None:
        entry = clusters.setdefault(
            key, {"key": key, "kind": kind, "label": label, "repos": [], "issues": []}
        )
        entry["issues"].append(issue.ref)
        if issue.repo not in entry["repos"]:
            entry["repos"].append(issue.repo)
        issue.cluster = key

    for issue in issues:
        if CI_RERUN_RE.search(issue.title):
            add("ci-rerun", "noise", "Re-run CI after the GitHub billing block", issue)
            continue
        way = WAYFINDER_RE.match(issue.title)
        if way:
            map_no = way.group(2)
            add(
                f"wayfinder:{issue.repo}:{map_no}",
                "map",
                f"{issue.repo} wayfinder map #{map_no}",
                issue,
            )
            continue
        follow = FOLLOW_UP_RE.match(issue.title)
        if follow:
            src_repo = follow.group(1) or issue.repo
            add(
                f"followup:{src_repo}:{follow.group(2)}",
                "followup",
                f"Follow-ups of {src_repo}#{follow.group(2)}",
                issue,
            )
            continue
        add(f"unclustered:{issue.repo}", "unclustered", f"{issue.repo}: ungrouped issues", issue)

    for entry in clusters.values():
        entry["size"] = len(entry["issues"])
    return clusters


# ---------------------------------------------------------------------------
# Linked pull requests
# ---------------------------------------------------------------------------

CLOSES_RE = re.compile(
    r"(?<![\w-])(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|part of)(?::\s*|\s+)"
    r"(?:https?://github\.com/([\w.-]+/[\w.-]+)/issues/|([\w.-]+/[\w.-]+)?#)(\d+)\b",
    re.I,
)
NEGATED_RE = re.compile(
    r"(?:\b(?:not|never|cannot|no longer)|n['\u2019]t)\s+(?:\w+\s+){0,2}$", re.I
)
BRANCH_RE = re.compile(r"(?:issue|followup|follow-up)[-_/]?(\d+)", re.I)


def closing_numbers(body: str, repo: str) -> set[str]:
    """Issue numbers of `repo` that a PR body says it closes or is part of."""
    numbers = set()
    for match in CLOSES_RE.finditer(body):
        other = match.group(1) or match.group(2)
        if other and other.lower() != repo.lower():
            continue
        if not NEGATED_RE.search(body, 0, match.start()):
            numbers.add(match.group(3))
    return numbers


def linked_prs_for(repo: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for pr in gh_paged(f"repos/{repo}/pulls", params="state=open"):
        numbers = closing_numbers(pr.get("body") or "", repo)
        branch = (pr.get("head") or {}).get("ref") or ""
        numbers.update(BRANCH_RE.findall(branch))
        for num in numbers:
            out[f"{repo}#{num}"].append({"number": pr["number"], "url": pr.get("html_url", "")})
    return dict(out)


# ---------------------------------------------------------------------------
# Scan
# ---------------------------------------------------------------------------


def scan_repo(repo: str, *, want_comments: bool) -> dict:
    raw_issues = gh_paged(f"repos/{repo}/issues", params="state=open&sort=created&direction=desc")
    issues = [
        issue_from_api(repo, raw) for raw in raw_issues if not raw.get("pull_request")
    ]
    prs = linked_prs_for(repo)

    if want_comments:
        with ThreadPoolExecutor(max_workers=8) as pool:
            targets = [i for i in issues if i.comments]
            for issue, comments in zip(
                targets,
                pool.map(
                    lambda i: gh_paged(
                        f"repos/{i.repo}/issues/{i.number}/comments", max_pages=3
                    ),
                    targets,
                ),
            ):
                if comments:
                    issue.latest_comment = (comments[-1].get("body") or "")[:4000]

    for issue in issues:
        flag_issue(issue, prs)

    return {"repo": repo, "issues": issues, "open_prs": sum(len(v) for v in prs.values())}


def cmd_scan(args: argparse.Namespace) -> int:
    repos = list(dict.fromkeys(args.repo))
    notes: list[str] = []
    bad = [r for r in repos + args.sensitive if r.count("/") != 1]
    if bad:
        print(f"error: not owner/name: {', '.join(bad)}", file=sys.stderr)
        return 2

    results: list[dict] = []
    for repo in repos:
        try:
            results.append(scan_repo(repo, want_comments=not args.no_comments))
        except GhError as exc:
            notes.append(f"{repo}: could not read ({exc}); report it as unscanned")

    all_issues = [i for r in results for i in r["issues"]]
    clusters = cluster_issues(all_issues)
    sensitive = set(args.sensitive)

    payload = {
        "repos": [r["repo"] for r in results],
        "notes": notes,
        "totals": {
            "issues": len(all_issues),
            "actionable": sum(1 for i in all_issues if actionable(i)),
            "needs_you": sum(
                1 for i in all_issues if any(f.startswith("needs_you:") for f in i.flags)
            ),
            "in_progress": sum(
                1 for i in all_issues if any(f.startswith("in_progress:") for f in i.flags)
            ),
            "clusters": len(clusters),
        },
        "per_repo": {
            r["repo"]: {
                "issues": len(r["issues"]),
                "actionable": sum(1 for i in r["issues"] if actionable(i)),
                "open_prs": r["open_prs"],
                "sensitive": r["repo"] in sensitive,
            }
            for r in results
        },
        "clusters": clusters,
        "issues": [
            {
                "ref": i.ref,
                "repo": i.repo,
                "number": i.number,
                "title": i.title,
                "url": i.url,
                "labels": i.labels,
                "created_at": i.created_at,
                "updated_at": i.updated_at,
                "flags": i.flags,
                "reasons": i.reasons,
                "cluster": i.cluster,
                "actionable": actionable(i),
                # Bodies of the sensitive repos never leave this machine.
                "body": ""
                if i.repo in sensitive
                else i.body[: args.body_chars],
                "latest_comment": ""
                if i.repo in sensitive
                else i.latest_comment[:600],
            }
            for i in all_issues
        ],
    }

    out = Path(args.out)
    out.write_text(json.dumps(payload, indent=2))
    print(f"{payload['totals']['issues']} open issues, "
          f"{payload['totals']['actionable']} actionable, "
          f"{payload['totals']['clusters']} clusters -> {out}")
    for note in notes:
        print(f"note: {note}")
    if not results:
        print("error: no repository could be read", file=sys.stderr)
        return 1
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.scan).read_text())
    print(f"{data['totals']['issues']} open issues in {len(data['repos'])} repos")
    if data.get("notes"):
        print(f"not read ({len(data['notes'])}):")
        for note in data["notes"]:
            print(f"  {note}")
    print(f"  actionable now : {data['totals']['actionable']}")
    print(f"  needs you      : {data['totals']['needs_you']}")
    print(f"  in progress    : {data['totals']['in_progress']}")
    print("\nrepo                         issues  actionable  open PRs")
    for repo, row in sorted(data["per_repo"].items(), key=lambda kv: -kv[1]["issues"]):
        print(f"  {repo:<28} {row['issues']:>5} {row['actionable']:>11} {row['open_prs']:>9}")
    print("\nclusters of 3 or more:")
    big = [c for c in data["clusters"].values() if c["size"] >= 3]
    for cluster in sorted(big, key=lambda c: -c["size"]):
        print(f"  {cluster['size']:>3}  {cluster['kind']:<12} {cluster['label']}")
    return 0


# ---------------------------------------------------------------------------
# Offline self-test
# ---------------------------------------------------------------------------


def cmd_selftest(args: argparse.Namespace) -> int:
    def mk(repo: str, number: int, title: str, **kw: Any) -> Issue:
        base = dict(
            repo=repo,
            number=number,
            title=title,
            body=kw.pop("body", "x" * 200),
            url="",
            labels=kw.pop("labels", []),
            created_at="",
            updated_at="",
            comments=0,
            assignees=kw.pop("assignees", []),
            blocked_by=kw.pop("blocked_by", 0),
            sub_issues=0,
        )
        base.update(kw)
        return Issue(**base)

    failures: list[str] = []
    ran: list[str] = []

    def check(name: str, cond: bool) -> None:
        ran.append(name)
        if not cond:
            failures.append(name)

    rerun = mk("acme/alpha", 1, "[Follow-up:#9] Re-run CI on main after the billing block")
    feature = mk("acme/alpha", 2, "[Follow-up:#9] Add alt text to the new figures")
    gpu = mk("acme/beta", 3, "Run the benchmark on a GPU")
    mapticket = mk("acme/beta", 4, "[wayfinder:map:7:P0] Rewrite the evaluator")
    child = mk("acme/beta", 5, "[wayfinder:implement:7:P1] Add the reranker")
    thin = mk("acme/alpha", 6, "Polish the GUI", body="tbd")
    blockedi = mk("acme/gamma", 7, "Wire the provider", blocked_by=2)
    withpr = mk("acme/gamma", 8, "Add the coverage predicate")
    claimed = mk(
        "acme/delta",
        9,
        "Verify the streaming path",
        latest_comment="**[run-single-phase-issue]** Phase 2/6: Implement",
    )

    fresh = {
        "single-phase stage": "**[run-single-phase-issue] PR opened** · model: m",
        "multi-phase phase": "**[run-multi-phase-issue] Phase 8/11: Docs** · iteration 1\n\n- done",
        "wayfinder claim": "**[wayfinder] Claimed**",
        "plain claim": "Claiming #9",
    }
    finished = {
        "single-phase done": "**[run-single-phase-issue] Done** · model: m\n\n- claimed #9",
        "multi-phase done": "**[run-multi-phase-issue] Done** · CI NOT RUN",
        "partly done": "**[run-multi-phase-issue] Partly done** · PR #3 merged",
        "done (partly)": "**[wayfinder] Done (partly)** · PR #3",
        "blocked": "**[wayfinder] Blocked** · 11 of 32 verified",
        "update": "**[wayfinder] Update** · PR #3",
        "reopened": "**[wayfinder] Reopened** · model: m",
    }
    for name, comment in {**fresh, **finished}.items():
        issue = mk("acme/delta", 9, "Verify the streaming path", latest_comment=comment)
        flag_issue(issue, {})
        check(f"claim flag: {name}", ("in_progress:claim" in issue.flags) == (name in fresh))
        if name in ("partly done", "done (partly)", "blocked"):
            check(f"partly_done flag: {name}", "partly_done" in issue.flags)

    issues = [rerun, feature, gpu, mapticket, child, thin, blockedi, withpr, claimed]
    prs = {"acme/gamma#8": [{"number": 88, "url": ""}]}
    for issue in issues:
        flag_issue(issue, prs)

    check("billing re-run is flagged needs_you", "needs_you:billing" in rerun.flags)
    check("plain follow-up stays actionable", actionable(feature))
    check("GPU work is flagged", "needs_you:paid_compute" in gpu.flags)
    check("map ticket is a container", "container" in mapticket.flags)
    check("implement ticket is not a container", "container" not in child.flags)
    check("thin body is flagged", "thin" in thin.flags)
    check("thin body is still actionable", actionable(thin))
    check("blocked_by is flagged", "blocked" in blockedi.flags)
    check("open PR marks in progress", "in_progress:pr" in withpr.flags)
    check("open PR is not actionable", not actionable(withpr))
    check("runner claim marks in progress", "in_progress:claim" in claimed.flags)
    check("every flag carries a reason", all(set(i.flags) <= set(i.reasons) for i in issues))

    clusters = cluster_issues(issues)
    check("re-runs cluster together", clusters["ci-rerun"]["issues"] == ["acme/alpha#1"])
    check(
        "wayfinder map and child share a cluster",
        clusters["wayfinder:acme/beta:7"]["size"] == 2,
    )
    check(
        "follow-ups cluster by source PR",
        clusters["followup:acme/alpha:9"]["issues"] == ["acme/alpha#2"],
    )
    check("every issue lands in exactly one cluster", all(i.cluster for i in issues))
    check(
        "cluster membership is complete",
        sum(c["size"] for c in clusters.values()) == len(issues),
    )

    cross = mk("acme/epsilon", 10, "[Follow-up:acme/alpha#9] Update the manifest")
    flag_issue(cross, {})
    cross_clusters = cluster_issues([cross])
    check(
        "cross-repo follow-up keys on the source repo",
        "followup:acme/alpha:9" in cross_clusters,
    )

    if failures:
        print("FAILED:")
        for name in failures:
            print(f"  - {name}")
        return 1
    print(f"selftest: all {len(ran)} checks passed")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan")
    p_scan.add_argument("--out", default="scan.json")
    p_scan.add_argument("--repo", action="append", required=True, help="owner/name; repeatable")
    p_scan.add_argument("--sensitive", action="append", default=[],
                        help="owner/name whose issue text stays out of the output; repeatable")
    p_scan.add_argument("--no-comments", action="store_true", help="skip latest-comment reads")
    p_scan.add_argument("--body-chars", type=int, default=1200)
    p_scan.set_defaults(func=cmd_scan)

    p_sum = sub.add_parser("summary")
    p_sum.add_argument("--scan", default="scan.json")
    p_sum.set_defaults(func=cmd_summary)

    sub.add_parser("selftest").set_defaults(func=cmd_selftest)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except GhError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
