# Architecture PredictAI

## Vue générale

PredictAI est une plateforme SaaS de prédiction du churn client.

```mermaid
flowchart TD

    USER[Utilisateur Web]
    API[Client API]

    CADDY[Caddy / HTTPS]
    DJANGO[Django / Gunicorn]

    DB[(PostgreSQL)]
    REDIS[(Redis)]

    CELERY[Celery Worker]
    BEAT[Celery Beat]

    ML[ML Engine]
    SHAP[SHAP]

    MLFLOW[MLflow]

    PROM[Prometheus]
    GRAFANA[Grafana]
    LOKI[Loki]
    ALLOY[Grafana Alloy]

    USER --> CADDY
    API --> CADDY

    CADDY --> DJANGO

    DJANGO --> DB
    DJANGO --> REDIS
    DJANGO --> ML

    ML --> SHAP
    ML --> MLFLOW

    REDIS --> CELERY
    BEAT --> CELERY

    CELERY --> DB
    CELERY --> ML

    DJANGO --> PROM
    CELERY --> PROM

    PROM --> GRAFANA

    ALLOY --> LOKI
    LOKI --> GRAFANA 