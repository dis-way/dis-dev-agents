#!/usr/bin/env python3
"""Check a pending review before it is posted, so that GitHub does not reject the whole of it.

Usage: python3 -I check-review.py FILES_JSON REVIEW_JSON HEAD_SHA

FILES_JSON is the output of `gh api repos/OWNER/REPO/pulls/NUMBER/files --paginate`, REVIEW_JSON the review to post to
`POST repos/OWNER/REPO/pulls/NUMBER/reviews`, and HEAD_SHA the head commit of the pull request you reviewed.

It checks that the review stays pending (no `event`), that `commit_id` is the head you reviewed, and that each comment is
on a line GitHub accepts: a line in a hunk of the diff of its file, on the side it names. It prints each problem and
exits with 1 when there is one.
"""

import json
import re
import sys

SEVERITIES = ("**blocking**", "**should**", "**question**")
REVIEW_KEYS = {"commit_id", "body", "comments"}
COMMENT_KEYS = {"path", "line", "side", "start_line", "start_side", "body"}
HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def read_json_stream(path):
    """`gh api --paginate` prints one JSON array per page, one after the other."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    decoder = json.JSONDecoder()
    values, i = [], 0
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if i == len(text):
            return values
        value, i = decoder.raw_decode(text, i)
        values.append(value)


def hunks(patch):
    """Each hunk of a patch as {"LEFT": set of lines, "RIGHT": set of lines}."""
    result, left, right = [], 0, 0
    for line in patch.splitlines():
        match = HUNK.match(line)
        if match:
            left, right = int(match.group(1)), int(match.group(2))
            result.append({"LEFT": set(), "RIGHT": set()})
        elif not result or line.startswith("\\"):
            continue
        elif line.startswith("+"):
            result[-1]["RIGHT"].add(right)
            right += 1
        elif line.startswith("-"):
            result[-1]["LEFT"].add(left)
            left += 1
        else:
            result[-1]["LEFT"].add(left)
            result[-1]["RIGHT"].add(right)
            left += 1
            right += 1
    return result


def check_comment(n, comment, files):
    problems = []
    where = f"comment {n}"
    if not isinstance(comment, dict):
        return [f"{where}: is not an object"]
    unknown = set(comment) - COMMENT_KEYS
    if unknown:
        problems.append(f"{where}: unknown keys {sorted(unknown)}")
    path = comment.get("path")
    where = f"comment {n} ({path}:{comment.get('line')})"
    body = comment.get("body")
    if not isinstance(body, str) or not body.strip():
        problems.append(f"{where}: no body")
    elif not body.lstrip().startswith(SEVERITIES):
        problems.append(f"{where}: the body does not start with a severity, one of {', '.join(SEVERITIES)}")
    if path not in files:
        return problems + [f"{where}: the path is not a file of the pull request; put the finding in the review body"]
    patch = files[path].get("patch")
    if not patch:
        return problems + [f"{where}: GitHub shows no diff for this file; put the finding in the review body"]
    side = comment.get("side")
    line = comment.get("line")
    if side not in ("LEFT", "RIGHT"):
        return problems + [f"{where}: side must be LEFT (a removed line) or RIGHT (an added or unchanged line)"]
    if not isinstance(line, int) or isinstance(line, bool):
        return problems + [f"{where}: line must be a number"]
    hunk = next((h for h in hunks(patch) if line in h[side]), None)
    if hunk is None:
        return problems + [f"{where}: line {line} on {side} is not in the diff; put the finding in the review body"]
    if "start_line" in comment or "start_side" in comment:
        start_line = comment.get("start_line")
        start_side = comment.get("start_side", side)
        if start_side not in ("LEFT", "RIGHT"):
            problems.append(f"{where}: start_side must be LEFT or RIGHT")
        elif not isinstance(start_line, int) or isinstance(start_line, bool):
            problems.append(f"{where}: start_line must be a number")
        elif start_line not in hunk[start_side]:
            problems.append(f"{where}: start_line {start_line} on {start_side} is not in the same hunk as line {line}")
        elif start_side == side and start_line >= line:
            problems.append(f"{where}: start_line must come before line")
    return problems


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    files_path, review_path, head_sha = sys.argv[1:]
    files = {}
    for page in read_json_stream(files_path):
        for f in page if isinstance(page, list) else [page]:
            files[f["filename"]] = f
    with open(review_path, encoding="utf-8") as f:
        review = json.load(f)

    problems = []
    if not isinstance(review, dict):
        sys.exit("the review is not a JSON object")
    if "event" in review:
        problems.append('the review has "event": leave it out, so the review stays pending')
    unknown = set(review) - REVIEW_KEYS - {"event"}
    if unknown:
        problems.append(f"the review has unknown keys {sorted(unknown)}")
    if review.get("commit_id") != head_sha:
        problems.append(f"commit_id is {review.get('commit_id')!r}, not the head you reviewed, {head_sha}")
    if not isinstance(review.get("body"), str) or not review["body"].strip():
        problems.append("the review has no body")
    comments = review.get("comments", [])
    if not isinstance(comments, list):
        problems.append("comments is not a list")
        comments = []
    for n, comment in enumerate(comments, 1):
        problems.extend(check_comment(n, comment, files))

    for problem in problems:
        print(problem)
    if problems:
        sys.exit(1)
    print(f"ok: a pending review with {len(comments)} inline comments, on {head_sha}")


if __name__ == "__main__":
    main()
