"""Prepare the pinned Playwright seccomp profile for a capability-free container."""

import argparse
import hashlib
import json
from pathlib import Path


UPSTREAM_SHA256 = "cc3e61cabda6bbc1e53e54d27ba4d55a9d3be829b6dd1a596f4a7b31b1cc7849"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("playwright_profile", type=Path)
    args = parser.parse_args()
    raw = args.playwright_profile.read_bytes()
    if hashlib.sha256(raw).hexdigest() != UPSTREAM_SHA256:
        parser.error("expected the pinned Playwright 1.62.0 profile")
    profile = json.loads(raw)
    chroot, = (rule for rule in profile["syscalls"] if rule["names"] == ["chroot"])
    # Chromium chroots inside its own user namespace. Keep the kernel's
    # capability check and let the seccomp filter pass that system call.
    chroot["includes"] = {}
    print(json.dumps(profile, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
