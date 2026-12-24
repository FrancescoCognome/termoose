from __future__ import annotations

import json
from .trusted_git import TrustedGitError, probe_git_candidate


def main() -> int:
    try:
        candidate = probe_git_candidate()
    except TrustedGitError as exc:
        print(json.dumps({"schema": "TAB-trusted-git-probe-v1", "status": "blocked",
                          "reason": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps({
        "schema": "TAB-trusted-git-probe-v1",
        "status": "passed",
        "executable": candidate.executable,
        "sha256": candidate.sha256,
        "version": candidate.version,
        "config_file": "~/.config/termoose/trusted-git.json",
        "written": False,
        "provenance_verified": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
