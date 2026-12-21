#!/usr/bin/env python3
"""Verify images before deployment. Any failure blocks the deployment."""
import os
import subprocess
import sys

REPO = "sonujha78/trustgate-supply-chain"
SERVICES = ["orders", "inventory", "notifications"]
IDENTITY = [
    "--certificate-identity",
    f"https://github.com/{REPO}/.github/workflows/build.yaml@refs/heads/main",
    "--certificate-oidc-issuer",
    "https://token.actions.githubusercontent.com",
]


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True,
                          timeout=180).stdout.strip()


def verify(image):
    if "@sha256:" not in image:
        sys.exit(f"BLOCKED {image}: not pinned by digest")
    checks = {
        "signature": ["cosign", "verify", image, *IDENTITY],
        "sbom": ["cosign", "verify-attestation", "--type", "spdxjson", image, *IDENTITY],
        "provenance": ["gh", "attestation", "verify", f"oci://{image}", "--repo", REPO],
        "pull": ["docker", "pull", image],
    }
    for name, cmd in checks.items():
        try:
            run(*cmd)
        except Exception as err:
            detail = (getattr(err, "stderr", None) or str(err))
            sys.exit(f"BLOCKED {image}: {name} check failed\n{str(detail)[-400:]}")
        print(f"  ok  {name}")
    user = run("docker", "image", "inspect", image, "--format", "{{.Config.User}}")
    if user.split(":")[0] in ("", "0", "root"):
        sys.exit(f"BLOCKED {image}: runs as root")
    print("  ok  non-root")


def main():
    if len(sys.argv) > 1:  # verify only, used for drills
        verify(sys.argv[1])
        print("ALLOWED")
        return
    sha = run("gh", "run", "list", "--workflow", "build.yaml", "--branch", "main",
              "--status", "success", "--limit", "1", "--json", "headSha",
              "--jq", ".[0].headSha")
    env = dict(os.environ)
    for service in SERVICES:
        repo = f"ghcr.io/sonujha78/trustgate-{service}"
        digest = run("docker", "buildx", "imagetools", "inspect", f"{repo}:{sha}",
                     "--format", "{{.Manifest.Digest}}")
        image = f"{repo}@{digest}"
        print(f"Checking {service}")
        verify(image)
        env[f"{service.upper()}_IMAGE"] = image
    subprocess.run(["docker", "compose", "-p", "trustgate-prod", "-f", "compose.prod.yaml",
                    "up", "-d", "--wait"], check=True, env=env)
    print("DEPLOYED")


if __name__ == "__main__":
    main()
