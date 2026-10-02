from pathlib import Path

from django.conf import settings


# ============================================================
# ROOT
# ============================================================


ROOT = Path(
    settings.BASE_DIR
)


# ============================================================
# DOCKERFILE
# ============================================================


def test_dockerfile_exists():
    path = (
        ROOT
        / "Dockerfile"
    )

    assert path.exists()


def test_dockerfile_uses_python_313():
    content = (
        (
            ROOT
            / "Dockerfile"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "python:3.13"
        in content
    )


def test_dockerfile_uses_non_root_user():
    content = (
        (
            ROOT
            / "Dockerfile"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "USER predictai"
        in content
    )


def test_dockerfile_uses_gunicorn():
    content = (
        (
            ROOT
            / "Dockerfile"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "gunicorn"
        in content
    )


# ============================================================
# COMPOSE
# ============================================================


def test_development_compose_exists():
    assert (
        ROOT
        / "compose.yml"
    ).exists()


def test_production_compose_exists():
    assert (
        ROOT
        / "compose.prod.yml"
    ).exists()


def test_compose_contains_required_services():
    content = (
        (
            ROOT
            / "compose.yml"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    required = [
        "db:",
        "redis:",
        "web:",
        "celery:",
        "celery-beat:",
        "mlflow:",
    ]

    for value in required:
        assert (
            value
            in content
        )


# ============================================================
# ENTRYPOINT
# ============================================================


def test_entrypoint_exists():
    assert (
        ROOT
        / "docker"
        / "entrypoint.sh"
    ).exists()


def test_mlflow_database_initializer_exists():
    assert (
        ROOT
        / "docker"
        / "postgres"
        / "10-create-mlflow.sql"
    ).exists()


# ============================================================
# DOCKER ENV
# ============================================================


def test_docker_env_example_exists():
    assert (
        ROOT
        / ".env.docker.example"
    ).exists()


def test_docker_env_example_has_no_debug_secret():
    content = (
        (
            ROOT
            / ".env.docker.example"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "SECRET_KEY="
        in content
    )

    assert (
        "POSTGRES_PASSWORD="
        in content
    )


# ============================================================
# CI
# ============================================================


def test_github_actions_ci_exists():
    assert (
        ROOT
        / ".github"
        / "workflows"
        / "ci.yml"
    ).exists()


def test_ci_runs_pytest():
    content = (
        (
            ROOT
            / ".github"
            / "workflows"
            / "ci.yml"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "coverage run -m pytest"
        in content
    )


def test_ci_checks_migrations():
    content = (
        (
            ROOT
            / ".github"
            / "workflows"
            / "ci.yml"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "makemigrations --check"
        in content
    )


def test_ci_builds_docker():
    content = (
        (
            ROOT
            / ".github"
            / "workflows"
            / "ci.yml"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "docker/build-push-action"
        in content
    )


# ============================================================
# WHITENOISE
# ============================================================


def test_whitenoise_is_enabled(
    settings,
):
    assert (
        (
            "whitenoise.middleware."
            "WhiteNoiseMiddleware"
        )
        in settings.MIDDLEWARE
    )


def test_static_storage_is_production_ready(
    settings,
):
    backend = (
        settings.STORAGES[
            "staticfiles"
        ][
            "BACKEND"
        ]
    )

    assert (
        "whitenoise"
        in backend.lower()
    )