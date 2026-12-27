"""Offline workflow checks with system PyYAML. No GitHub or Docker calls."""

import re
from pathlib import Path

import yaml

source = Path(".github/workflows/ci.yml").read_text()
doc = yaml.load(source, Loader=yaml.BaseLoader)
assert doc["permissions"] == {"contents": "read"}
assert set(doc["on"]) == {"push", "pull_request"}
assert doc["concurrency"]["cancel-in-progress"] == "true"
assert not any(k in source for k in ("secrets.", "pull_request_target", "self-hosted", "--force"))
assert set(doc["jobs"]) == {"backend", "frontend", "postgres"}
for job in doc["jobs"].values():
    assert 0 < int(job["timeout-minutes"]) <= 30
    for step in job["steps"]:
        if "uses" in step:
            assert re.fullmatch(
                r"actions/(checkout|setup-python|setup-node)@[0-9a-f]{40}", step["uses"]
            )
            if step["uses"].startswith("actions/checkout"):
                assert step["with"]["persist-credentials"] == "false"
pg = doc["jobs"]["postgres"]
assert pg["runs-on"] == "ubuntu-24.04"
service = pg["services"]["postgres"]
assert service["image"] == "postgres:17" and service["ports"] == ["5432/tcp"]
assert "POSTGRES_PASSWORD" not in service["env"]
assert "pg_isready" in service["options"]
contract = pg["steps"][-1]
assert contract["env"]["AUTOHEAL_HOSTED_TEST"] == "1"
assert all(
    k in contract["run"]
    for k in ("::test_hosted_postgres", "--junitxml", "len(cases)==1", "not list(cases[0])")
)
print("Workflow structure OK")
