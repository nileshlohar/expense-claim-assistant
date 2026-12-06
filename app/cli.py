"""Command-line chat client (module M4):  python -m app.cli --employee E1001

Talks to the dialogue manager in-process (no server needed). Type 'quit' to exit.
Piped input also works:  printf 'taxi 450 yesterday\nR-1\n' | python -m app.cli --employee E1001
"""
from __future__ import annotations

import argparse
import sys

from app.api.validation import sanitize_message
from app.factory import build_manager


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ClaimBot CLI")
    ap.add_argument("--employee", help="employee ID, e.g. E1001 (otherwise the bot asks)")
    ap.add_argument("--session", help="resume an existing session id")
    ap.add_argument("--db", help="SQLite path (default: CLAIMBOT_DB)")
    args = ap.parse_args(argv)

    manager = build_manager(args.db)
    session_id, employee = args.session, args.employee
    interactive = sys.stdin.isatty()
    print("ClaimBot - expense claim assistant. Type 'quit' to exit.")
    while True:
        try:
            line = input("you> " if interactive else "")
        except EOFError:
            break
        if line.strip().lower() in {"quit", "exit", ":q"}:
            break
        if not interactive:
            print(f"you> {line}")
        res = manager.handle(session_id, sanitize_message(line), employee_id=employee)
        session_id, employee = res.session_id, None
        print(f"bot> {res.reply}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
