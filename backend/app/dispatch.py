"""Start a pipeline run now: GitHub workflow_dispatch (hosted) or a local background process (dev)."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass

import httpx

from ytgen.core.config import Settings


@dataclass
class Dispatcher:
    settings: Settings

    def dispatch(self, reason: str) -> bool:
        mode = self.settings.dispatch_mode
        if mode == "github" and self.settings.github_repo and self.settings.github_dispatch_token:
            resp = httpx.post(
                f"https://api.github.com/repos/{self.settings.github_repo}/actions/workflows/"
                f"{self.settings.github_workflow}/dispatches",
                json={"ref": "main", "inputs": {"reason": reason[:100]}},
                headers={
                    "Authorization": f"Bearer {self.settings.github_dispatch_token}",
                    "Accept": "application/vnd.github+json",
                },
                timeout=15,
            )
            return resp.status_code == 204
        if mode == "local":
            subprocess.Popen([sys.executable, "-m", "ytgen.cli", "tick"], start_new_session=True)
            return True
        return False
