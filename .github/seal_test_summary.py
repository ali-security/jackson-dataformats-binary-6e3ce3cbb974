#!/usr/bin/env python3
"""Print a compact surefire test summary (per-suite lines, totals, skip reasons).

Parses */target/surefire-reports/TEST-*.xml so the CI log ends with the
passing-test count and one line per skipped test with its reason.
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET


def find_skip_reason(classname, method):
    rel = classname.split("$")[0].replace(".", "/") + ".java"
    for src in glob.glob("*/src/test/java/" + rel):
        try:
            lines = open(src, encoding="utf-8").read().splitlines()
        except OSError:
            continue
        start = None
        for i, line in enumerate(lines):
            if re.search(r"\b" + re.escape(method) + r"\s*\(", line) and not line.strip().startswith("import"):
                start = i
                break
        if start is None:
            continue
        for j in range(max(0, start - 5), min(len(lines), start + 40)):
            text = lines[j].strip()
            if text.startswith("import"):
                continue
            if "@Disabled" in text or "assume" in text.lower():
                return text
    return None


def main():
    files = sorted(glob.glob("*/target/surefire-reports/TEST-*.xml"))
    total = failed = errors = skipped = 0
    per_module = {}
    skips = []
    for path in files:
        module = path.split(os.sep)[0]
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            continue
        t = int(root.get("tests", 0))
        f = int(root.get("failures", 0))
        e = int(root.get("errors", 0))
        s = int(root.get("skipped", 0))
        total += t
        failed += f
        errors += e
        skipped += s
        m = per_module.setdefault(module, [0, 0, 0, 0])
        m[0] += t
        m[1] += f
        m[2] += e
        m[3] += s
        for case in root.iter("testcase"):
            sk = case.find("skipped")
            if sk is not None:
                cls = case.get("classname", "")
                name = case.get("name", "")
                msg = (sk.get("message") or "").strip()
                if not msg:
                    msg = find_skip_reason(cls, name) or "no reason recorded by runner"
                skips.append("SKIPPED: %s.%s -- %s" % (cls, name, msg))
    print("=" * 72)
    print("SEAL TEST SUMMARY (%d surefire report files)" % len(files))
    for module, (t, f, e, s) in sorted(per_module.items()):
        print("MODULE %-10s Tests run: %d, Passed: %d, Failures: %d, Errors: %d, Skipped: %d"
              % (module, t, t - f - e - s, f, e, s))
    print("TEST SUMMARY: Tests run: %d, Passed: %d, Failures: %d, Errors: %d, Skipped: %d"
          % (total, total - failed - errors - skipped, failed, errors, skipped))
    for line in skips:
        print(line)
    print("=" * 72)
    if not files:
        print("No surefire reports found", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
