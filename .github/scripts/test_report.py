"""Publish only case names and outcomes. Raw runner reports can contain tokens."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["backend", "frontend", "postgres", "browser", "demo", "cart"])
    parser.add_argument("raw", type=Path, nargs="+")
    args = parser.parse_args()
    cases = [case for path in args.raw for case in ET.parse(path).findall(".//testcase")]
    counts = Counter()
    postgres = Counter()
    safe = ET.Element("testsuite", name=args.suite)
    for case in cases:
        name = case.attrib["name"]
        source = case.get("classname", "")
        outcome = next((key for key in ("error", "failure", "skipped") if case.find(key) is not None), "passed")
        counts[outcome] += 1
        result = ET.SubElement(safe, "testcase", name=name, classname=source, time=case.get("time", "0"))
        if outcome != "passed":
            ET.SubElement(result, outcome)
        module = source.rsplit(".", 1)[-1]
        if outcome == "passed" and (
            module == "test_cart_postgres"
            or (module == "test_final_postgres" and name.startswith(("test_fresh_migrations", "test_populated_002")))
            or (module == "test_orders" and (name.startswith("test_postgres_") or "[postgres]" in name))
            or (module == "test_seller_products" and name.startswith("test_postgres_"))
        ):
            postgres[module] += 1
    for attr, key in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
        safe.set(attr, str(counts[key]))
    safe.set("tests", str(len(cases)))
    destination = Path("ci-reports")
    destination.mkdir(exist_ok=True)
    ET.ElementTree(safe).write(destination / f"{args.suite}.xml", encoding="utf-8", xml_declaration=True)
    summary = f"{args.suite} | {counts['passed']} passed, {counts['failure']} failed, {counts['error']} errors, {counts['skipped']} skipped"
    if args.suite == "postgres":
        summary += f". PostgreSQL integration cases: {sum(postgres.values())} ({dict(postgres)})"
    print(summary)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
        print(summary, file=output)
    if not cases or counts["failure"] or counts["error"] or (args.suite != "backend" and counts["skipped"]):
        raise SystemExit("Required test outcomes are missing or unsuccessful")
    if args.suite == "postgres" and postgres.keys() != {
        "test_cart_postgres", "test_final_postgres", "test_orders", "test_seller_products",
    }:
        raise SystemExit("Missing a required PostgreSQL test family")
    if args.suite in {"backend", "postgres"}:
        # The basic job collects the whole suite, including its guarded skips.
        # A different selection in the integration job must fail the gate.
        inventory = sorted((case.get("classname", ""), case.attrib["name"]) for case in cases)
        digest = sha256(json.dumps(inventory).encode("utf-8")).hexdigest()
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"inventory={digest}", file=output)


if __name__ == "__main__":
    main()
