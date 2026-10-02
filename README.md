# PredictAI

PredictAI est une plateforme SaaS développée avec Django et
Machine Learning pour l'analyse et la prédiction du churn client.

Le projet associe une application Web, une API REST, un moteur
de Machine Learning explicable, des traitements asynchrones,
un système MLOps, une infrastructure Docker et une plateforme
complète d'observabilité.

## Fonctionnalités principales

- Authentification utilisateur
- Gestion de profils
- Prédiction individuelle du churn
- Prédictions Batch par fichier CSV
- Historique avancé
- Filtres, recherche et exports
- Dashboard analytique Plotly
- Probabilité de churn
- Classification du niveau de risque
- Explications SHAP
- API REST v1
- Authentification API par token
- Documentation OpenAPI
- Swagger UI
- ReDoc
- Notifications
- Journal d'audit
- MLflow
- Registry de modèles
- Retraining asynchrone
- Celery
- Redis
- PostgreSQL
- Docker
- GitHub Actions
- Prometheus
- Grafana
- Loki
- Grafana Alloy
- Caddy / HTTPS
- Sauvegardes de production

## Technologies

### Backend

- Python 3.13
- Django 5.2
- Django REST Framework
- PostgreSQL
- Redis
- Celery

### Machine Learning

- pandas
- NumPy
- scikit-learn
- SHAP
- MLflow

### Frontend

- Bootstrap 5
- Bootstrap Icons
- JavaScript
- Plotly

### Infrastructure

- Docker
- Docker Compose
- Gunicorn
- WhiteNoise
- Caddy
- GitHub Actions

### Observabilité

- django-prometheus
- Prometheus
- Grafana
- Loki
- Grafana Alloy
- Celery Exporter
- PostgreSQL Exporter
- Redis Exporter

## Architecture

```mermaid
flowchart TD

    USER[Utilisateur]
    API[Client API]

    CADDY[Caddy HTTPS]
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
```    