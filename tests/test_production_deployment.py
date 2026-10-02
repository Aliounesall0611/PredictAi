from pathlib import Path

from django.conf import settings


ROOT = Path(
    settings.BASE_DIR
)


# ============================================================
# CADDY
# ============================================================


def test_caddyfile_exists():

    assert (
        ROOT
        / "deploy"
        / "Caddyfile"
    ).exists()


def test_caddy_reverse_proxies_django():

    content = (
        (
            ROOT
            / "deploy"
            / "Caddyfile"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "reverse_proxy web:8000"
        in content
    )


def test_metrics_are_not_publicly_exposed():

    content = (
        (
            ROOT
            / "deploy"
            / "Caddyfile"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "/metrics"
        in content
    )

    assert (
        "404"
        in content
    )


# ============================================================
# DEPLOY COMPOSE
# ============================================================


def test_deploy_compose_exists():

    assert (
        ROOT
        / "compose.deploy.yml"
    ).exists()


def test_deploy_compose_contains_caddy():

    content = (
        (
            ROOT
            / "compose.deploy.yml"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "caddy:"
        in content
    )

    assert (
        '"80:80"'
        in content
    )

    assert (
        '"443:443"'
        in content
    )


# ============================================================
# ENV
# ============================================================


def test_production_env_example_exists():

    assert (
        ROOT
        / ".env.production.example"
    ).exists()


def test_production_env_is_secure():

    content = (
        (
            ROOT
            / ".env.production.example"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "DEBUG=false"
        in content
    )

    assert (
        "PREDICTAI_ENV=production"
        in content
    )

    assert (
        "SECURE_SSL_REDIRECT=true"
        in content
    )

    assert (
        "SESSION_COOKIE_SECURE=true"
        in content
    )

    assert (
        "CSRF_COOKIE_SECURE=true"
        in content
    )


# ============================================================
# BACKUPS
# ============================================================


def test_backup_script_exists():

    assert (
        ROOT
        / "deploy"
        / "backup.sh"
    ).exists()


def test_restore_script_exists():

    assert (
        ROOT
        / "deploy"
        / "restore.sh"
    ).exists()


def test_backup_includes_database_and_media():

    content = (
        (
            ROOT
            / "deploy"
            / "backup.sh"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "pg_dump"
        in content
    )

    assert (
        "media.tar.gz"
        in content
    )


# ============================================================
# DEPLOY SCRIPT
# ============================================================


def test_deploy_script_exists():

    assert (
        ROOT
        / "deploy"
        / "deploy.sh"
    ).exists()


def test_deploy_runs_django_deployment_check():

    content = (
        (
            ROOT
            / "deploy"
            / "deploy.sh"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    assert (
        "manage.py check"
        in content
    )

    assert (
        "--deploy"
        in content
    )


# ============================================================
# CI DEPLOY
# ============================================================


def test_deploy_workflow_exists():

    assert (
        ROOT
        / ".github"
        / "workflows"
        / "deploy.yml"
    ).exists()