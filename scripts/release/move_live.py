#!/usr/bin/env python3
"""Move the `live` alias of every function together, and put them back on a failure.

    move_live.py move FUNCTIONS TARGET SAVED   # TARGET is a {key: version} file, or - for the new versions in FUNCTIONS
    move_live.py restore FUNCTIONS SAVED       # put every function back where SAVED says

FUNCTIONS is `terraform output -json functions`: {key: {name, version}}. `move`
records the current version of each function in SAVED before it changes any,
and if a later move fails it restores the ones already moved. One script serves
release and rollback, so the five functions never move by two different rules.
"""
from __future__ import annotations

import json
import subprocess
import sys
from typing import Callable

Aws = Callable[..., str]

#: Functions a release deleted, still named in the records of older releases.
#: A rollback to one of those leaves them out; any other unknown name is refused.
RETIRED = frozenset({"voice-relay"})


def aws_cli(*args: str) -> str:
    done = subprocess.run(["aws", *args], capture_output=True, text=True, check=False)
    if done.returncode:
        raise RuntimeError(f"aws {' '.join(args[:2])} failed: {done.stderr.strip()[:300]}")
    return done.stdout.strip()


def current(aws: Aws, name: str) -> str:
    return aws("lambda", "get-alias", "--function-name", name, "--name", "live",
               "--query", "FunctionVersion", "--output", "text")


def point(aws: Aws, name: str, version: str) -> None:
    aws("lambda", "update-alias", "--function-name", name, "--name", "live", "--function-version", str(version))


def move(functions: dict, target: dict, saved_path: str, aws: Aws = aws_cli, log=print) -> int:
    for key in sorted((set(target) & RETIRED) - set(functions)):
        log(f"::warning::{key} no longer exists and is left out")
        target = {name: version for name, version in target.items() if name != key}
    unknown = sorted(set(target) - set(functions))
    if unknown:
        log(f"::error::no such function: {', '.join(unknown)}")
        return 2
    saved = {key: current(aws, functions[key]["name"]) for key in sorted(target)}
    with open(saved_path, "w", encoding="utf-8") as handle:
        json.dump(saved, handle, indent=1)
    moved: list[str] = []
    try:
        for key in sorted(target):
            point(aws, functions[key]["name"], target[key])
            moved.append(key)
            log(f"{key}: live {saved[key]} -> {target[key]}")
    except RuntimeError as error:
        log(f"::error::{error}")
        log("moving the functions back to where they were")
        failed = _restore(functions, {k: saved[k] for k in sorted(target)}, aws, log)
        if failed:
            log(f"::error::could not restore: {', '.join(failed)}")
        return 1
    return 0


def _restore(functions: dict, saved: dict, aws: Aws, log) -> list[str]:
    failed = []
    for key in sorted(saved):
        try:
            point(aws, functions[key]["name"], saved[key])
            log(f"{key}: live back at {saved[key]}")
        except RuntimeError as error:
            log(f"::error::{error}")
            failed.append(key)
    return failed


def restore(functions: dict, saved: dict, aws: Aws = aws_cli, log=print) -> int:
    return 1 if _restore(functions, saved, aws, log) else 0


def main(argv: list[str]) -> int:
    def load(path: str) -> dict:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    if len(argv) == 5 and argv[1] == "move":
        functions = load(argv[2])
        target = {k: v["version"] for k, v in functions.items()} if argv[3] == "-" else load(argv[3])
        return move(functions, target, argv[4])
    if len(argv) == 4 and argv[1] == "restore":
        return restore(load(argv[2]), load(argv[3]))
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
