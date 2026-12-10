"""Operator-managed reviewed articles. Examples in AI_SETUP.md."""

import argparse
from companion import Knowledge


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="buddy_knowledge.sqlite")
    p.add_argument("--import-json")
    p.add_argument("--search")
    a = p.parse_args()
    k = Knowledge(a.db)
    try:
        if a.import_json:
            print("Imported", k.load(a.import_json), "reviewed articles.")
        if a.search:
            for r in k.search(a.search):
                print(
                    r["id"]
                    + " | "
                    + r["title"]
                    + "\n"
                    + r["body"]
                    + "\nSource: "
                    + r["source"]
                    + "\n"
                )
        print("Total articles:", k.count())
    finally:
        k.close()


if __name__ == "__main__":
    main()
