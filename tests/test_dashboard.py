import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


def create_prediction(
    user,
    probability,
    prediction,
    risk_level,
    batch=None,
):
    return Prediction.objects.create(
        user=user,
        batch=batch,
        input_data={
            "gender": "Female",
        },
        prediction=prediction,
        prediction_label=(
            "Churn"
            if prediction == 1
            else "No Churn"
        ),
        churn_probability=probability,
        risk_level=risk_level,
        threshold=0.45,
        model_name="Test Model",
        model_version="1.0.0",
    )


def create_batch(
    user,
    filename="clients.csv",
    status=None,
    total_rows=0,
    successful_rows=0,
    failed_rows=0,
    churn_count=0,
    no_churn_count=0,
):
    if status is None:
        status = (
            PredictionBatch.STATUS_COMPLETED
        )

    return PredictionBatch.objects.create(
        user=user,
        original_filename=filename,
        status=status,
        total_rows=total_rows,
        successful_rows=successful_rows,
        failed_rows=failed_rows,
        churn_count=churn_count,
        no_churn_count=no_churn_count,
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="dashboard@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def other_user(db):
    return User.objects.create_user(
        email="other-dashboard@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def authenticated_client(
    client,
    user,
):
    client.force_login(
        user
    )

    return client


@pytest.mark.django_db
def test_dashboard_requires_login(
    client,
):
    response = client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert response.status_code == 302


@pytest.mark.django_db
def test_dashboard_loads(
    authenticated_client,
):
    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert response.status_code == 200

    assert (
        "dashboard/dashboard.html"
        in [
            template.name
            for template
            in response.templates
        ]
    )


@pytest.mark.django_db
def test_dashboard_statistics(
    authenticated_client,
    user,
):
    create_prediction(
        user=user,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 2
    )

    assert (
        response.context[
            "churn_count"
        ]
        == 1
    )

    assert (
        response.context[
            "no_churn_count"
        ]
        == 1
    )

    assert (
        response.context[
            "churn_rate"
        ]
        == 50.0
    )

    assert (
        response.context[
            "average_probability_percent"
        ]
        == 50.0
    )

    assert (
        response.context[
            "low_risk_count"
        ]
        == 1
    )

    assert (
        response.context[
            "medium_risk_count"
        ]
        == 0
    )

    assert (
        response.context[
            "high_risk_count"
        ]
        == 1
    )


@pytest.mark.django_db
def test_dashboard_only_uses_current_user_data(
    authenticated_client,
    user,
    other_user,
):
    create_prediction(
        user=user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=other_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 1
    )

    assert (
        response.context[
            "churn_count"
        ]
        == 0
    )

    recent_predictions = (
        response.context[
            "recent_predictions"
        ]
    )

    assert all(
        prediction.user == user
        for prediction
        in recent_predictions
    )


@pytest.mark.django_db
def test_dashboard_batch_statistics(
    authenticated_client,
    user,
):
    create_batch(
        user=user,
        filename="clients-1.csv",
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
        total_rows=10,
        successful_rows=8,
        failed_rows=2,
        churn_count=3,
        no_churn_count=5,
    )

    create_batch(
        user=user,
        filename="clients-2.csv",
        status=(
            PredictionBatch.STATUS_FAILED
        ),
        total_rows=5,
        successful_rows=0,
        failed_rows=5,
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 2
    )

    assert (
        response.context[
            "completed_batches"
        ]
        == 1
    )

    assert (
        response.context[
            "failed_batches"
        ]
        == 1
    )

    assert (
        response.context[
            "total_batch_rows"
        ]
        == 15
    )

    assert (
        response.context[
            "successful_batch_rows"
        ]
        == 8
    )

    assert (
        response.context[
            "failed_batch_rows"
        ]
        == 7
    )

    assert (
        response.context[
            "batch_success_rate"
        ]
        == 53.33
    )

    assert (
        response.context[
            "batch_churn_rate"
        ]
        == 37.5
    )


@pytest.mark.django_db
def test_dashboard_batch_only_uses_current_user_data(
    authenticated_client,
    user,
    other_user,
):
    create_batch(
        user=user,
        filename="mine.csv",
        total_rows=10,
        successful_rows=9,
        failed_rows=1,
        churn_count=4,
        no_churn_count=5,
    )

    create_batch(
        user=other_user,
        filename="private.csv",
        total_rows=100,
        successful_rows=100,
        churn_count=100,
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 1
    )

    assert (
        response.context[
            "total_batch_rows"
        ]
        == 10
    )

    recent_batches = (
        response.context[
            "recent_batches"
        ]
    )

    assert all(
        batch.user == user
        for batch
        in recent_batches
    )

    content = response.content.decode(
        "utf-8"
    )

    assert "mine.csv" in content
    assert "private.csv" not in content


@pytest.mark.django_db
def test_dashboard_does_not_double_count_batch_predictions(
    authenticated_client,
    user,
):
    batch = create_batch(
        user=user,
        filename="clients.csv",
        total_rows=1,
        successful_rows=1,
        churn_count=1,
    )

    create_prediction(
        user=user,
        probability=0.80,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 1
    )

    assert (
        response.context[
            "churn_count"
        ]
        == 1
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 1
    )

    assert (
        response.context[
            "successful_batch_rows"
        ]
        == 1
    )


@pytest.mark.django_db
def test_dashboard_prediction_chart_data(
    authenticated_client,
    user,
):
    create_prediction(
        user=user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=user,
        probability=0.45,
        prediction=0,
        risk_level="medium",
    )

    create_prediction(
        user=user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    risk_chart = response.context[
        "risk_chart"
    ]

    assert risk_chart[
        "values"
    ] == [
        1,
        1,
        1,
    ]

    activity_chart = response.context[
        "activity_chart"
    ]

    assert len(
        activity_chart[
            "labels"
        ]
    ) == 7

    assert len(
        activity_chart[
            "totals"
        ]
    ) == 7

    assert len(
        activity_chart[
            "churn"
        ]
    ) == 7


@pytest.mark.django_db
def test_dashboard_prediction_source_chart(
    authenticated_client,
    user,
):
    create_prediction(
        user=user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    batch = create_batch(
        user=user,
        total_rows=1,
        successful_rows=1,
    )

    create_prediction(
        user=user,
        probability=0.80,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    chart = response.context[
        "prediction_source_chart"
    ]

    assert chart[
        "labels"
    ] == [
        "Manuel",
        "CSV",
    ]

    assert chart[
        "values"
    ] == [
        1,
        1,
    ]


@pytest.mark.django_db
def test_dashboard_batch_status_chart(
    authenticated_client,
    user,
):
    create_batch(
        user=user,
        filename="completed.csv",
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
    )

    create_batch(
        user=user,
        filename="failed.csv",
        status=(
            PredictionBatch.STATUS_FAILED
        ),
    )

    create_batch(
        user=user,
        filename="pending.csv",
        status=(
            PredictionBatch.STATUS_PENDING
        ),
    )

    create_batch(
        user=user,
        filename="processing.csv",
        status=(
            PredictionBatch.STATUS_PROCESSING
        ),
    )

    response = authenticated_client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    chart = response.context[
        "batch_status_chart"
    ]

    assert chart[
        "labels"
    ] == [
        "Terminés",
        "Échecs",
        "En attente",
        "En cours",
    ]

    assert chart[
        "values"
    ] == [
        1,
        1,
        1,
        1,
    ]