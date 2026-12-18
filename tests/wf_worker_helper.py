"""Child-process workflow worker used by the restart-recovery test.

Runs the real orchestration executor against the test database with a labelled
deterministic router. The parent test kills this process to simulate a crash and
starts a second process to prove recovery. Not collected by pytest (no test_ prefix).
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

AGENT_PATTERN = re.compile(r"AGENT CONTRACT \(([a-zA-Z0-9_.\-]+)@")


def main() -> int:
    config = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    from dynamism.config import Settings
    from dynamism.context import configure
    from dynamism.db.bootstrap import ensure_database
    from dynamism.db.session import init_engine
    from dynamism.services.orchestration import executor, providers

    settings = Settings(
        environment="test",
        data_dir=Path(config["data_dir"]),
        database_url=config["database_url"],
        log_level="WARNING",
        gateway_url="http://127.0.0.1:9",
        gateway_timeout_seconds=0.2,
    )
    configure(settings)
    init_engine(settings.effective_database_url)
    ensure_database(settings)

    log_path = Path(config["log"])
    delays: dict[str, float] = config.get("delays", {})
    outputs: dict[str, object] = config.get("outputs", {})

    class FileRouter:
        @staticmethod
        def _log(record: dict[str, object]) -> None:
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record) + "\n")

        def capabilities(self) -> dict[str, object]:
            return {"capabilities": {"chat": ["mdl_child"]}, "models": 1}

        def generate(self, messages: list[dict[str, str]], **kwargs: object) -> dict[str, object]:
            text = "\n".join(str(item.get("content") or "") for item in messages)
            match = AGENT_PATTERN.search(text)
            agent_id = match.group(1) if match else "unknown"
            started = time.monotonic()
            self._log({"event": "start", "agent_id": agent_id, "at": started})
            time.sleep(float(delays.get(agent_id, 0.01)))
            self._log({"event": "end", "agent_id": agent_id, "at": time.monotonic()})
            output = outputs.get(agent_id)
            if output is None:
                output = {"summary": "Child helper default output."}
            return {
                "status": "ok",
                "output": {"content": json.dumps(output), "parsed": output},
                "model": {
                    "id": "mdl_child",
                    "name": "child-stub",
                    "runtime": "stub",
                    "version_digest": "sha256:stub",
                    "is_mock": True,
                },
                "usage": {"completion_tokens": 10, "total_tokens": 20},
                "timing": {"total_ms": 1},
            }

    providers.router_provider = lambda: FileRouter()
    resumed = executor.recover_running_workflows()
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline and executor.active_runners():
        time.sleep(0.05)
    print(json.dumps({"resumed": resumed}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
