"""The production stack (docker-compose.prod.yml, deploy/Caddyfile, backend/.env.production.example).

These tests read the files as text, so they need no Docker. The compose file is at the root of the
repository, which the backend container does not mount: point KIOLA_REPO_ROOT at a folder that holds
it (for example after `docker cp`), or run the tests where the whole repository is visible. The
tests are skipped when the file cannot be found.
"""

import os
import re
from pathlib import Path

import pytest
import yaml

from app.modules.rag_infra.service import MAX_DOCUMENT_BYTES
from scripts import seed_demo

REPO_ROOT = Path(os.environ.get("KIOLA_REPO_ROOT") or Path(__file__).resolve().parents[2])
COMPOSE_FILE = REPO_ROOT / "docker-compose.prod.yml"

pytestmark = pytest.mark.skipif(
    not COMPOSE_FILE.exists(), reason=f"{COMPOSE_FILE} is not visible from here"
)

TWELVE_GIB = 12 * 1024**3
RUNS_ONCE = {"migrate"}


@pytest.fixture(scope="module")
def compose() -> dict:
    return yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def services(compose) -> dict[str, dict]:
    return compose["services"]


def _bytes(limit: str | int) -> int:
    """`2g`, `512m` or a number of bytes, as Compose writes a memory limit."""
    if isinstance(limit, int):
        return limit
    match = re.fullmatch(r"(\d+)([kmg]?)b?", limit.lower())
    assert match, f"Unreadable memory limit: {limit!r}"
    unit = {"": 1, "k": 1024, "m": 1024**2, "g": 1024**3}[match.group(2)]
    return int(match.group(1)) * unit


def _depends_on(service: dict) -> dict[str, str]:
    """The `depends_on` of a service as {name: condition}."""
    depends = service.get("depends_on", {})
    if isinstance(depends, list):
        return {name: "service_started" for name in depends}
    return {name: value.get("condition", "service_started") for name, value in depends.items()}


class TestIsolation:
    def test_the_project_has_its_own_name_so_it_never_shares_a_volume_with_development(
        self, compose
    ):
        assert compose["name"] == "kiola-prod"


class TestWhatIsPublic:
    def test_only_the_edge_publishes_ports_and_they_are_80_and_443(self, services):
        published = {name: s["ports"] for name, s in services.items() if s.get("ports")}
        assert published == {"caddy": ["80:80", "443:443"]}

    def test_no_service_shares_the_host_network(self, services):
        assert not [n for n, s in services.items() if s.get("network_mode") == "host"]

    def test_there_is_no_pgadmin_and_no_mailpit(self, services):
        for name, service in services.items():
            text = f"{name} {service.get('image', '')} {service.get('container_name', '')}".lower()
            assert "pgadmin" not in text and "mailpit" not in text, name

    def test_the_api_is_reached_only_through_the_edge(self, services):
        assert "backend" in services and not services["backend"].get("ports")
        assert _depends_on(services["caddy"]) == {"backend": "service_healthy"}


class TestEveryServiceIsLookedAfter:
    def test_every_service_restarts_by_itself_except_the_one_that_runs_once(self, services):
        for name, service in services.items():
            expected = "no" if name in RUNS_ONCE else "unless-stopped"
            assert str(service.get("restart")) == expected, name

    def test_every_service_has_a_memory_limit_and_log_rotation(self, services):
        for name, service in services.items():
            assert _bytes(service["mem_limit"]) > 0, name
            options = service["logging"]["options"]
            assert service["logging"]["driver"] == "json-file", name
            assert options["max-size"] and options["max-file"], name

    def test_the_memory_limits_fit_the_machine(self, services):
        total = sum(_bytes(s["mem_limit"]) for n, s in services.items() if n not in RUNS_ONCE)
        # The ceilings may add up to a little more than the machine (the two AI workers do not
        # peak together, and the guide adds swap), but never far more.
        assert total <= 12.5 * 1024**3, f"{total / 1024**3:.1f} GiB"
        assert total >= 8 * 1024**3, "the limits are suspiciously low for the models"

    def test_the_celery_memory_recycle_sits_below_the_container_limit(self, services):
        worker = services["worker-ai"]
        recycle_kib = int(re.search(r"--max-memory-per-child=(\d+)", worker["command"]).group(1))
        assert recycle_kib * 1024 < _bytes(worker["mem_limit"])

    @pytest.mark.parametrize("name", ["db", "redis", "minio", "backend"])
    def test_the_services_that_others_wait_for_have_a_health_check(self, services, name):
        assert services[name]["healthcheck"]["test"]


class TestStartOrder:
    def test_the_migration_waits_for_a_healthy_database(self, services):
        assert _depends_on(services["migrate"]) == {"db": "service_healthy"}
        assert services["migrate"]["command"] == "alembic upgrade head"

    @pytest.mark.parametrize("name", ["backend", "worker", "worker-rag", "worker-ai", "beat"])
    def test_the_app_starts_after_the_migration_ended_successfully(self, services, name):
        assert _depends_on(services[name]).get("migrate") == "service_completed_successfully"

    @pytest.mark.parametrize("name", ["backend", "worker", "worker-rag", "worker-ai", "beat"])
    def test_the_app_waits_for_a_healthy_redis(self, services, name):
        assert _depends_on(services[name]).get("redis") == "service_healthy"

    @pytest.mark.parametrize("name", ["backend", "worker-rag"])
    def test_what_uses_the_object_storage_waits_for_it(self, services, name):
        assert _depends_on(services[name]).get("minio") == "service_healthy"


class TestCodeAndData:
    def test_no_code_is_mounted_from_the_host(self, services):
        for name, service in services.items():
            for volume in service.get("volumes", []):
                source = volume.split(":")[0] if isinstance(volume, str) else volume["source"]
                assert not source.startswith(("./backend", "./frontend", ".:", "/app")), (
                    name,
                    volume,
                )

    def test_the_data_is_in_named_volumes_that_survive_a_restart(self, compose, services):
        volumes = set(compose["volumes"])
        assert {"db_data", "minio_data", "hf_cache", "caddy_data"} <= volumes
        assert any(v.startswith("db_data:") for v in services["db"]["volumes"])
        assert any(v.startswith("minio_data:") for v in services["minio"]["volumes"])
        assert any(v.startswith("caddy_data:") for v in services["caddy"]["volumes"])

    @pytest.mark.parametrize("name", ["backend", "worker-rag", "worker-ai"])
    def test_the_services_that_load_the_models_share_their_cache(self, services, name):
        assert any(v.startswith("hf_cache:") for v in services[name]["volumes"])

    def test_the_backend_services_share_one_image(self, services):
        images = {
            services[n]["image"] for n in ("backend", "worker", "worker-rag", "worker-ai", "beat")
        }
        assert images == {"kiola-backend:latest"}


class TestSecrets:
    def test_a_missing_secret_stops_the_start_with_a_message(self, compose):
        text = COMPOSE_FILE.read_text(encoding="utf-8")
        for variable in ("POSTGRES_PASSWORD", "MINIO_ROOT_USER", "MINIO_ROOT_PASSWORD", "API_HOST"):
            assert f"${{{variable}:?" in text, variable

    def test_the_development_defaults_are_not_in_the_file(self):
        text = COMPOSE_FILE.read_text(encoding="utf-8")
        for default in (
            "minioadmin",
            "kiola:kiola@",
            "POSTGRES_PASSWORD: kiola",
            "dev-signing-secret",
        ):
            assert default not in text, default

    def test_every_variable_of_the_compose_file_is_in_the_example(self):
        text = COMPOSE_FILE.read_text(encoding="utf-8")
        example = (REPO_ROOT / "backend" / ".env.production.example").read_text(encoding="utf-8")
        defined = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", example, flags=re.M))
        used = set(re.findall(r"\$\{([A-Z][A-Z0-9_]*)", text))
        assert used <= defined, sorted(used - defined)

    def test_the_example_holds_placeholders_only(self):
        example = (REPO_ROOT / "backend" / ".env.production.example").read_text(encoding="utf-8")
        values = dict(re.findall(r"^([A-Z][A-Z0-9_]*)=(.*)$", example, flags=re.M))
        for name in (
            "POSTGRES_PASSWORD",
            "MINIO_ROOT_USER",
            "MINIO_ROOT_PASSWORD",
            "JWT_SECRET_KEY",
            "PROVIDER_ENCRYPTION_KEY",
            "SMS_WEBHOOK_SIGNING_SECRET",
            "DEMO_PLATFORM_ADMIN_PASSWORD",
            "DEMO_HEALTH_PASSWORD",
            "DEMO_AGRICULTURE_PASSWORD",
            "DEMO_EDUCATION_PASSWORD",
        ):
            assert values[name] == "set", name
        assert values["TURNSTILE_SECRET_KEY"].startswith("1x"), "only the public test key"
        assert "gmail.com" not in example

    def test_the_example_has_every_variable_of_the_demo_script(self):
        example = (REPO_ROOT / "backend" / ".env.production.example").read_text(encoding="utf-8")
        defined = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", example, flags=re.M))
        assert set(seed_demo.ENV_NAMES) <= defined

    def test_the_example_is_not_ignored_by_git(self):
        rules = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        assert "!.env.production.example" in rules
        assert rules.index("!.env.production.example") > rules.index(".env.*")


class TestEdge:
    def test_the_edge_accepts_a_document_upload_and_sets_the_security_headers(self):
        caddyfile = (REPO_ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8")
        limit = re.search(r"max_size\s+(\d+)MB", caddyfile)
        assert limit and int(limit.group(1)) * 1024**2 > MAX_DOCUMENT_BYTES
        assert "Strict-Transport-Security" in caddyfile
        assert "X-Content-Type-Options" in caddyfile
        assert "reverse_proxy backend:8000" in caddyfile
        assert "{$API_HOST}" in caddyfile
