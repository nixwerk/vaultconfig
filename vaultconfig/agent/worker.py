"""Background process entry point for the local secret agent."""

from __future__ import annotations

import argparse
from pathlib import Path

from vaultconfig.agent.server import AgentServer


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the locked local secret agent")
    parser.add_argument("--runtime-dir", type=Path, required=True)
    parser.add_argument("--profiles-file", type=Path, required=True)
    arguments = parser.parse_args()
    AgentServer(
        runtime_dir=arguments.runtime_dir,
        profiles_path=arguments.profiles_file,
    ).serve_forever()


if __name__ == "__main__":
    main()
