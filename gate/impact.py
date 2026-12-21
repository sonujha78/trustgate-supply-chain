#!/usr/bin/env python3
"""Find which running services contain a package, using signed SBOMs."""
import base64
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from gate import IDENTITY, run


def packages(image):
    out = run("cosign", "verify-attestation", "--type", "spdxjson", image, *IDENTITY)
    statement = json.loads(base64.b64decode(json.loads(out.splitlines()[-1])["payload"]))
    return statement["predicate"]["packages"]


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: impact.py PACKAGE")
    target = sys.argv[1].lower()
    ids = run("docker", "ps", "-q", "--filter",
              "label=com.docker.compose.project=trustgate-prod").split()
    if not ids:
        sys.exit("No running services found. Deploy first.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"# Impact report: {target}", "", f"Generated: {now}", "",
             "| Service | Affected | Versions | Image |", "| --- | --- | --- | --- |"]
    for cid in ids:
        image = run("docker", "inspect", cid, "--format", "{{.Config.Image}}")
        service = run("docker", "inspect", cid, "--format",
                      '{{index .Config.Labels "com.docker.compose.service"}}')
        found = sorted({p.get("versionInfo", "?") for p in packages(image)
                        if p["name"].lower() == target})
        lines.append(f"| {service} | {'YES' if found else 'no'} | "
                     f"{', '.join(found) or '-'} | `{image.split('@')[1][:19]}` |")
    report = "\n".join(lines) + "\n"
    Path("reports").mkdir(exist_ok=True)
    Path(f"reports/impact-{target}.md").write_text(report)
    print(report)


if __name__ == "__main__":
    main()
