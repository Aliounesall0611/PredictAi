from pathlib import Path

from django.conf import settings


ROOT = Path(
    settings.BASE_DIR
)


# ============================================================
# PROMETHEUS
# ============================================================


def test_prometheus_config_exists():

    assert (
        ROOT
        / "monitoring"
        / "prometheus"
        / "prometheus.yml"
    ).exists()


def test_prometheus_alert_rules_exist():

    assert (
        ROOT
        / "monitoring"
        / "prometheus"
        / "rules"
        / "predictai.yml"
    ).exists()


# ============================================================
# GRAFANA
# ============================================================


def test_grafana_datasource_exists():

    assert (
        ROOT
        / "monitoring"
        / "grafana"
        / "provisioning"
        / "datasources"
        / "datasources.yml"
    ).exists()


def test_grafana_dashboard_provider_exists():

    assert (
        ROOT
        / "monitoring"
        / "grafana"
        / "provisioning"
        / "dashboards"
        / "dashboards.yml"
    ).exists()


def test_predictai_dashboard_exists():

    assert (
        ROOT
        / "monitoring"
        / "grafana"
        / "dashboards"
        / "predictai-overview.json"
    ).exists()


# ============================================================
# LOGS
# ============================================================


def test_loki_configuration_exists():

    assert (
        ROOT
        / "monitoring"
        / "loki"
        / "loki-config.yml"
    ).exists()


def test_alloy_configuration_exists():

    assert (
        ROOT
        / "monitoring"
        / "alloy"
        / "config.alloy"
    ).exists()


# ============================================================
# COMPOSE
# ============================================================


def test_observability_compose_exists():

    assert (
        ROOT
        / "compose.observability.yml"
    ).exists()


def test_observability_services_present():

    content = (
        (
            ROOT
            / "compose.observability.yml"
        )
        .read_text(
            encoding="utf-8"
        )
    )

    required = [
        "prometheus:",
        "grafana:",
        "loki:",
        "alloy:",
        "celery-exporter:",
        "redis-exporter:",
        "postgres-exporter:",
    ]

    for service in required:

        assert (
            service
            in content
        )


# ============================================================
# GUNICORN
# ============================================================


def test_gunicorn_prometheus_config_exists():

    path = (
        ROOT
        / "gunicorn.conf.py"
    )

    assert path.exists()

    content = (
        path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        "PROMETHEUS_MULTIPROC_DIR"
        in content
    )

    assert (
        "mark_process_dead"
        in content
    )