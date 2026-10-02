from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.predictions.history_services import (
    parse_history_filters,
)
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def history_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "history-advanced@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def history_other_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "history-private@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def history_client(
    client,
    history_user,
):
    client.force_login(
        history_user
    )

    return client


# ============================================================
# HELPERS
# ============================================================


def create_batch(
    *,
    user,
    filename="clients.csv",
):
    return (
        PredictionBatch.objects.create(
            user=user,
            original_filename=(
                filename
            ),
            status=(
                PredictionBatch
                .STATUS_COMPLETED
            ),
            total_rows=1,
            successful_rows=1,
            failed_rows=0,
            churn_count=1,
            no_churn_count=0,
        )
    )


def create_prediction(
    *,
    user,
    probability,
    prediction,
    risk_level,
    batch=None,
    model_name="Test Model",
    model_version="1.0.0",
    days_ago=0,
    contract="Month-to-month",
    payment_method="Electronic check",
):
    item = (
        Prediction.objects.create(
            user=user,
            batch=batch,
            input_data={
                "gender": "Female",
                "SeniorCitizen": "No",
                "tenure": 12,
                "Contract": contract,
                "InternetService": (
                    "Fiber optic"
                ),
                "PaymentMethod": (
                    payment_method
                ),
                "MonthlyCharges": 89.50,
                "TotalCharges": 1074.00,
            },
            prediction=prediction,
            prediction_label=(
                "Churn"
                if prediction == 1
                else "No Churn"
            ),
            churn_probability=(
                probability
            ),
            risk_level=(
                risk_level
            ),
            threshold=0.30,
            model_name=(
                model_name
            ),
            model_version=(
                model_version
            ),
        )
    )

    if days_ago:
        created_at = (
            timezone.now()
            - timedelta(
                days=days_ago
            )
        )

        (
            Prediction.objects
            .filter(
                pk=item.pk
            )
            .update(
                created_at=(
                    created_at
                )
            )
        )

        item.refresh_from_db()

    return item


# ============================================================
# PAGE
# ============================================================


@pytest.mark.django_db
def test_advanced_history_page_loads(
    history_client,
):
    response = (
        history_client.get(
            reverse(
                "predictions:history"
            )
        )
    )

    assert (
        response.status_code
        == 200
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Historique des prédictions"
        in content
    )

    assert (
        "Recherche et filtres"
        in content
    )

    assert (
        "CSV détaillé"
        in content
    )


# ============================================================
# RECHERCHE DANS LES DONNÉES CLIENT
# ============================================================


@pytest.mark.django_db
def test_history_searches_customer_data(
    history_client,
    history_user,
):
    expected = (
        create_prediction(
            user=history_user,
            probability=0.85,
            prediction=1,
            risk_level="high",
            contract=(
                "Two year"
            ),
        )
    )

    create_prediction(
        user=history_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
        contract=(
            "Month-to-month"
        ),
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "q": "Two year",
            },
        )
    )

    page = (
        response.context[
            "page_obj"
        ]
    )

    ids = [
        item.pk
        for item
        in page.object_list
    ]

    assert ids == [
        expected.pk
    ]


# ============================================================
# RECHERCHE FICHIER CSV
# ============================================================


@pytest.mark.django_db
def test_history_searches_batch_filename(
    history_client,
    history_user,
):
    batch = (
        create_batch(
            user=history_user,
            filename=(
                "clients-prioritaires.csv"
            ),
        )
    )

    expected = (
        create_prediction(
            user=history_user,
            batch=batch,
            probability=0.90,
            prediction=1,
            risk_level="high",
        )
    )

    create_prediction(
        user=history_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "q": (
                    "prioritaires"
                ),
            },
        )
    )

    ids = [
        item.pk
        for item
        in response.context[
            "page_obj"
        ].object_list
    ]

    assert ids == [
        expected.pk
    ]


# ============================================================
# RECHERCHE PAR ID
# ============================================================


@pytest.mark.django_db
def test_history_searches_by_prediction_id(
    history_client,
    history_user,
):
    expected = (
        create_prediction(
            user=history_user,
            probability=0.90,
            prediction=1,
            risk_level="high",
        )
    )

    create_prediction(
        user=history_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "q": str(
                    expected.pk
                ),
            },
        )
    )

    ids = [
        item.pk
        for item
        in response.context[
            "page_obj"
        ].object_list
    ]

    assert ids == [
        expected.pk
    ]


# ============================================================
# FILTRES COMBINÉS
# ============================================================


@pytest.mark.django_db
def test_history_combines_risk_decision_and_source(
    history_client,
    history_user,
):
    batch = create_batch(
        user=history_user
    )

    expected = (
        create_prediction(
            user=history_user,
            batch=batch,
            probability=0.90,
            prediction=1,
            risk_level="high",
        )
    )

    create_prediction(
        user=history_user,
        batch=batch,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=history_user,
        probability=0.95,
        prediction=1,
        risk_level="high",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "risk": "high",
                "decision": "churn",
                "source": "batch",
            },
        )
    )

    ids = [
        item.pk
        for item
        in response.context[
            "page_obj"
        ].object_list
    ]

    assert ids == [
        expected.pk
    ]


# ============================================================
# DATE + PROBABILITÉ
# ============================================================


@pytest.mark.django_db
def test_history_filters_date_and_probability(
    history_client,
    history_user,
):
    expected = (
        create_prediction(
            user=history_user,
            probability=0.80,
            prediction=1,
            risk_level="high",
        )
    )

    create_prediction(
        user=history_user,
        probability=0.30,
        prediction=1,
        risk_level="medium",
    )

    create_prediction(
        user=history_user,
        probability=0.95,
        prediction=1,
        risk_level="high",
        days_ago=30,
    )

    date_from = (
        timezone.localdate()
        - timedelta(
            days=7
        )
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "date_from": (
                    date_from
                    .isoformat()
                ),
                "min_probability": "70",
                "max_probability": "90",
            },
        )
    )

    ids = [
        item.pk
        for item
        in response.context[
            "page_obj"
        ].object_list
    ]

    assert ids == [
        expected.pk
    ]


# ============================================================
# VERSION DU MODÈLE
# ============================================================


@pytest.mark.django_db
def test_history_filters_model_version(
    history_client,
    history_user,
):
    create_prediction(
        user=history_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
        model_version="1.0.0",
    )

    expected = (
        create_prediction(
            user=history_user,
            probability=0.80,
            prediction=1,
            risk_level="high",
            model_version="2.0.0",
        )
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "model_version": (
                    "2.0.0"
                ),
            },
        )
    )

    ids = [
        item.pk
        for item
        in response.context[
            "page_obj"
        ].object_list
    ]

    assert ids == [
        expected.pk
    ]


# ============================================================
# TRI
# ============================================================


@pytest.mark.django_db
def test_history_sorts_by_probability_ascending(
    history_client,
    history_user,
):
    high = create_prediction(
        user=history_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    low = create_prediction(
        user=history_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "sort": (
                    "probability_asc"
                ),
            },
        )
    )

    ids = [
        item.pk
        for item
        in response.context[
            "page_obj"
        ].object_list
    ]

    assert ids == [
        low.pk,
        high.pk,
    ]


# ============================================================
# PAGINATION CONFIGURABLE
# ============================================================


@pytest.mark.django_db
def test_history_page_size_can_be_changed(
    history_client,
    history_user,
):
    for index in range(
        30
    ):
        create_prediction(
            user=history_user,
            probability=0.20,
            prediction=0,
            risk_level="low",
            model_name=(
                f"Model {index}"
            ),
        )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "page_size": "25",
                "page": "2",
            },
        )
    )

    page = (
        response.context[
            "page_obj"
        ]
    )

    assert (
        page.paginator.per_page
        == 25
    )

    assert (
        len(
            page.object_list
        )
        == 5
    )


# ============================================================
# PARAMÈTRES INVALIDES
# ============================================================


def test_invalid_history_filters_fall_back_safely():
    filters = (
        parse_history_filters(
            {
                "risk": "danger",
                "decision": "maybe",
                "source": "ftp",
                "sort": "random",
                "page_size": "999",
                "min_probability": "-10",
                "max_probability": "300",
            }
        )
    )

    assert (
        filters.risk
        == "all"
    )

    assert (
        filters.decision
        == "all"
    )

    assert (
        filters.source
        == "all"
    )

    assert (
        filters.sort
        == "newest"
    )

    assert (
        filters.page_size
        == 10
    )

    assert (
        filters.min_probability
        is None
    )

    assert (
        filters.max_probability
        is None
    )


# ============================================================
# ORDRE DES BORNES
# ============================================================


def test_history_normalizes_reversed_ranges():
    filters = (
        parse_history_filters(
            {
                "date_from": (
                    "2026-09-30"
                ),
                "date_to": (
                    "2026-09-01"
                ),
                "min_probability": (
                    "90"
                ),
                "max_probability": (
                    "20"
                ),
            }
        )
    )

    assert (
        filters.date_from
        .isoformat()
        == "2026-09-01"
    )

    assert (
        filters.date_to
        .isoformat()
        == "2026-09-30"
    )

    assert (
        filters.min_probability
        == 20.0
    )

    assert (
        filters.max_probability
        == 90.0
    )


# ============================================================
# STATISTIQUES
# ============================================================


@pytest.mark.django_db
def test_history_statistics_follow_filters(
    history_client,
    history_user,
):
    create_prediction(
        user=history_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=history_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "risk": "high",
            },
        )
    )

    stats = (
        response.context[
            "history_stats"
        ]
    )

    assert (
        stats[
            "total"
        ]
        == 1
    )

    assert (
        stats[
            "churn_count"
        ]
        == 1
    )

    assert (
        stats[
            "high_risk_count"
        ]
        == 1
    )

    assert (
        stats[
            "high_risk_percent"
        ]
        == 100.0
    )


# ============================================================
# ISOLATION UTILISATEUR
# ============================================================


@pytest.mark.django_db
def test_advanced_history_remains_user_isolated(
    history_client,
    history_user,
    history_other_user,
):
    own = (
        create_prediction(
            user=history_user,
            probability=0.20,
            prediction=0,
            risk_level="low",
        )
    )

    create_prediction(
        user=history_other_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            )
        )
    )

    ids = [
        item.pk
        for item
        in response.context[
            "page_obj"
        ].object_list
    ]

    assert ids == [
        own.pk
    ]


# ============================================================
# EXPORT : AUTHENTIFICATION
# ============================================================


@pytest.mark.django_db
def test_history_export_requires_login(
    client,
):
    response = (
        client.get(
            reverse(
                "predictions:history"
            ),
            {
                "export": "csv",
            },
        )
    )

    assert (
        response.status_code
        == 302
    )


# ============================================================
# EXPORT CSV DÉTAILLÉ
# ============================================================


@pytest.mark.django_db
def test_history_detailed_csv_export(
    history_client,
    history_user,
):
    create_prediction(
        user=history_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
        model_name=(
            "PredictAI Test"
        ),
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "export": "csv",
            },
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        "text/csv"
        in response[
            "Content-Type"
        ]
    )

    assert (
        "attachment"
        in response[
            "Content-Disposition"
        ]
    )

    content = (
        response.content.decode(
            "utf-8-sig"
        )
    )

    assert (
        "Probabilité de churn (%)"
        in content
    )

    assert (
        "PredictAI Test"
        in content
    )


# ============================================================
# EXPORT RESPECTE LES FILTRES
# ============================================================


@pytest.mark.django_db
def test_history_csv_export_respects_filters(
    history_client,
    history_user,
):
    batch = (
        create_batch(
            user=history_user,
            filename=(
                "important.csv"
            ),
        )
    )

    create_prediction(
        user=history_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
        model_name=(
            "High Export Model"
        ),
    )

    create_prediction(
        user=history_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
        model_name=(
            "Low Export Model"
        ),
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "export": "csv",
                "risk": "high",
                "source": "batch",
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8-sig"
        )
    )

    assert (
        "High Export Model"
        in content
    )

    assert (
        "important.csv"
        in content
    )

    assert (
        "Low Export Model"
        not in content
    )


# ============================================================
# EXPORT ISOLÉ PAR UTILISATEUR
# ============================================================


@pytest.mark.django_db
def test_history_csv_export_is_user_isolated(
    history_client,
    history_user,
    history_other_user,
):
    create_prediction(
        user=history_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
        model_name="My Model",
    )

    create_prediction(
        user=history_other_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
        model_name=(
            "Private Other Model"
        ),
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "export": "csv",
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8-sig"
        )
    )

    assert (
        "My Model"
        in content
    )

    assert (
        "Private Other Model"
        not in content
    )


# ============================================================
# CSV INJECTION
# ============================================================


@pytest.mark.django_db
def test_history_csv_export_protects_against_formula_injection(
    history_client,
    history_user,
):
    batch = (
        create_batch(
            user=history_user,
            filename=(
                "=HYPERLINK('evil').csv"
            ),
        )
    )

    create_prediction(
        user=history_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "export": "csv",
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8-sig"
        )
    )

    assert (
        "'=HYPERLINK"
        in content
    )


# ============================================================
# EXPORT ANALYTIQUE
# ============================================================


@pytest.mark.django_db
def test_history_analytics_export(
    history_client,
    history_user,
):
    create_prediction(
        user=history_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=history_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "export": (
                    "analytics"
                ),
            },
        )
    )

    assert (
        response.status_code
        == 200
    )

    content = (
        response.content.decode(
            "utf-8-sig"
        )
    )

    assert (
        "Synthèse"
        in content
    )

    assert (
        "Total prédictions"
        in content
    )

    assert (
        "Risques"
        in content
    )

    assert (
        "Sources"
        in content
    )

    assert (
        "Modèles"
        in content
    )


# ============================================================
# PAGINATION CONSERVE LES FILTRES
# ============================================================


@pytest.mark.django_db
def test_history_pagination_preserves_filters(
    history_client,
    history_user,
):
    for _ in range(
        12
    ):
        create_prediction(
            user=history_user,
            probability=0.90,
            prediction=1,
            risk_level="high",
        )

    response = (
        history_client.get(
            reverse(
                "predictions:history"
            ),
            {
                "risk": "high",
                "page_size": "10",
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "risk=high"
        in content
    )

    assert (
        "page=2"
        in content
    )