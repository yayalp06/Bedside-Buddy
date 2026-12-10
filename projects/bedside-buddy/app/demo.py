"""Rebuildable classroom demonstration; passwords generated anew, never printed."""

import argparse, getpass, secrets
from pathlib import Path
from backend import Backend, ROOT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="bedside_demo.sqlite")
    parser.add_argument(
        "--init",
        action="store_true",
        help="Initialize imported-only database; prompts for administrator password",
    )
    args = parser.parse_args()
    if Path(args.db).exists():
        parser.error("Choose a new database path to protect existing work")
    b = Backend(args.db)
    try:
        password = (
            getpass.getpass("New administrator password (12+ characters): ")
            if args.init
            else secrets.token_urlsafe(24)
        )
        b.bootstrap(password)
        a = b.login("admin", password)
        b.import_sources(
            a,
            ROOT / "sources/Bedside_Buddy_Validated_Master.csv",
            ROOT / "sources/Bedside_Buddy_Content_Library.json",
        )
        if not args.init:
            for uid, role, pid in [
                ("patient-demo", "patient", "100001"),
                ("staff-demo", "staff", None),
            ]:
                b.create_user(a, uid, role, password, pid)
            p = b.login("patient-demo", password)
            s = b.login("staff-demo", password)
            rid = b.request(p, "100001", "Demo: may I have a blanket?")
            b.acknowledge(s, rid, "Simulated staff acknowledgement")
            print("SIMULATED workflow:", b.queue(s))
        print("Imported 100 synthetic patients. Database:", args.db)
    finally:
        b.close()


if __name__ == "__main__":
    main()
