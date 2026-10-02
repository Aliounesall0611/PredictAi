from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.predictions.models import Prediction


# ============================================================
# DONNÉES DE TEST
# ============================================================


VALID_PAYLOAD = {
    "gender": "Female",
    "SeniorCitizen": "No",
    "Partner": "Yes",
    "Dependents": "No",
    "tenure": 12,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "Fiber optic",
    "OnlineSecurity": "No",
    "OnlineBackup": "Yes",
    "DeviceProtection": "No",
    "TechSupport": "No",
    "StreamingTV": "Yes",
    "StreamingMovies": "Yes",
    "Contract": "Month-to-month",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Electronic check",
    "MonthlyCharges": "89.50",
    "TotalCharges": "1074.00",
}


HIGH_RISK_RESULT = {
    "prediction": 1,
    "prediction_label": "Churn",
    "churn_probability": 0.82,
    "churn_probability_percent": 82.0,
    "threshold": 0.45,
    "model_name": "PredictAI Churn",
    "model_version": "1.0.0",
}


LOW_RISK_RESULT = {
    "prediction": 0,
    "prediction_label": "No Churn",
    "churn_probability": 0.20,
    "churn_probability_percent": 20.0,
    "threshold": 0.45,
    "model_name": "PredictAI Churn",
    "model_version": "1.0.0",
}

# ============================================================
# MOCK SHAP POUR LES PARCOURS API
# ============================================================


def build_mock_explanation(
    *,
    customer_data,
    prediction_result,
):
    """
    Produit un snapshot SHAP cohérent avec
    le résultat ML mocké du parcours API.

    Les calculs SHAP réels sont testés dans
    les suites dédiées à l'explicabilité.
    """

    prediction = (
        prediction_result[
            "prediction"
        ]
    )

    if prediction == 1:
        shap_value = 0.5
        direction = "increase"
        direction_label = (
            "Augmente le risque"
        )
    else:
        shap_value = -0.5
        direction = "decrease"
        direction_label = (
            "Réduit le risque"
        )

    factor = {
        "feature": "Contract",
        "label": "Type de contrat",
        "description": (
            "Facteur SHAP utilisé "
            "pour le test d'intégration."
        ),
        "raw_value": customer_data.get(
            "Contract"
        ),
        "value": "Mensuel",
        "shap_value": shap_value,
        "absolute_shap_value": abs(
            shap_value
        ),
        "contribution_share_percent": 100.0,
        "direction": direction,
        "direction_label": direction_label,
        "importance": "high",
        "importance_label": (
            "Influence forte"
        ),
        "is_engineered": False,
    }

    return {
        "schema_version": 1,
        "method": "SHAP TreeExplainer",
        "model_name": (
            prediction_result[
                "model_name"
            ]
        ),
        "model_version": (
            prediction_result[
                "model_version"
            ]
        ),
        "prediction": prediction,
        "prediction_label": (
            prediction_result[
                "prediction_label"
            ]
        ),
        "churn_probability": (
            prediction_result[
                "churn_probability"
            ]
        ),
        "churn_probability_percent": (
            prediction_result[
                "churn_probability_percent"
            ]
        ),
        "threshold": (
            prediction_result[
                "threshold"
            ]
        ),
        "base_value": 0.0,
        "raw_model_output": 0.0,
        "reconstructed_probability": (
            prediction_result[
                "churn_probability"
            ]
        ),
        "reconstructed_probability_percent": (
            prediction_result[
                "churn_probability_percent"
            ]
        ),
        "feature_count": 22,
        "transformed_feature_count": 53,
        "top_factors": [factor],
        "factors": [factor],
    }


@pytest.fixture(autouse=True)
def mocked_api_explanation():
    """
    Tous les tests de ce module qui mockent
    predict_churn() doivent également utiliser
    un snapshot SHAP cohérent.
    """

    with patch(
        (
            "apps.predictions."
            "api_views."
            "build_prediction_explanation_snapshot"
        ),
        side_effect=build_mock_explanation,
    ) as mocked_explanation:
        yield mocked_explanation


# ============================================================
# OUTILS
# ============================================================


def obtain_token(
    client,
    email,
    password,
):
    """
    Obtient un vrai token via
    l'endpoint d'authentification.

    On évite ici de créer directement
    Token.objects.create() afin de tester
    réellement le parcours API.
    """

    response = client.post(
        reverse(
            "api_accounts:token"
        ),
        {
            "email": email,
            "password": password,
        },
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        "token"
        in response.data
    )

    return response.data[
        "token"
    ]


def authenticate_client(
    client,
    token,
):
    """
    Configure le token DRF
    sur un APIClient.
    """

    client.credentials(
        HTTP_AUTHORIZATION=(
            f"Token {token}"
        )
    )


# ============================================================
# PARCOURS COMPLET API
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.get_model_info"
)
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_complete_api_user_journey(
    mocked_predict,
    mocked_model_info,
):
    """
    Teste le parcours complet :

    1. connexion
    2. token
    3. /me/
    4. prédiction
    5. historique
    6. détail
    7. statistiques
    8. informations modèle
    9. révocation du token
    10. accès refusé après révocation
    """

    # --------------------------------------------------------
    # 1. CRÉATION DU COMPTE
    # --------------------------------------------------------

    email = "journey@test.com"
    password = "StrongPass123!"

    user = User.objects.create_user(
        email=email,
        password=password,
        first_name="Alioune",
        last_name="Test",
    )

    client = APIClient()

    # --------------------------------------------------------
    # 2. CONNEXION ET TOKEN
    # --------------------------------------------------------

    token = obtain_token(
        client,
        email,
        password,
    )

    authenticate_client(
        client,
        token,
    )

    # --------------------------------------------------------
    # 3. UTILISATEUR COURANT
    # --------------------------------------------------------

    me_response = client.get(
        reverse(
            "api_current_user"
        )
    )

    assert (
        me_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        me_response.data[
            "id"
        ]
        == user.id
    )

    assert (
        me_response.data[
            "email"
        ]
        == email
    )

    assert (
        me_response.data[
            "first_name"
        ]
        == "Alioune"
    )

    assert (
        "password"
        not in me_response.data
    )

    # --------------------------------------------------------
    # 4. PRÉDICTION
    # --------------------------------------------------------

    mocked_predict.return_value = (
        HIGH_RISK_RESULT
    )

    predict_response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        VALID_PAYLOAD,
        format="json",
    )

    assert (
        predict_response.status_code
        == status.HTTP_201_CREATED
    )

    assert (
        predict_response.data[
            "prediction"
        ]
        == 1
    )

    assert (
        predict_response.data[
            "prediction_label"
        ]
        == "Churn"
    )

    assert (
        predict_response.data[
            "risk_level"
        ]
        == "high"
    )

    prediction_id = (
        predict_response.data[
            "id"
        ]
    )

    # --------------------------------------------------------
    # 5. VÉRIFICATION BASE DE DONNÉES
    # --------------------------------------------------------

    assert (
        Prediction.objects.filter(
            id=prediction_id,
            user=user,
        ).exists()
    )

    # --------------------------------------------------------
    # 6. HISTORIQUE
    # --------------------------------------------------------

    history_response = client.get(
        reverse(
            "api_predictions:prediction_list"
        )
    )

    assert (
        history_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        history_response.data[
            "count"
        ]
        == 1
    )

    assert (
        len(
            history_response.data[
                "results"
            ]
        )
        == 1
    )

    assert (
        history_response.data[
            "results"
        ][0][
            "id"
        ]
        == prediction_id
    )

    # --------------------------------------------------------
    # 7. DÉTAIL DE LA PRÉDICTION
    # --------------------------------------------------------

    detail_response = client.get(
        reverse(
            "api_predictions:prediction_detail",
            kwargs={
                "pk": prediction_id,
            },
        )
    )

    assert (
        detail_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        detail_response.data[
            "id"
        ]
        == prediction_id
    )

    assert (
        detail_response.data[
            "input_data"
        ][
            "gender"
        ]
        == "Female"
    )

    assert (
        detail_response.data[
            "input_data"
        ][
            "tenure"
        ]
        == 12
    )

    # --------------------------------------------------------
    # 8. STATISTIQUES
    # --------------------------------------------------------

    stats_response = client.get(
        reverse(
            "api_predictions:stats"
        )
    )

    assert (
        stats_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        stats_response.data[
            "predictions"
        ][
            "total"
        ]
        == 1
    )

    assert (
        stats_response.data[
            "predictions"
        ][
            "churn_count"
        ]
        == 1
    )

    assert (
        stats_response.data[
            "predictions"
        ][
            "no_churn_count"
        ]
        == 0
    )

    assert (
        stats_response.data[
            "predictions"
        ][
            "by_risk"
        ][
            "high"
        ]
        == 1
    )

    # --------------------------------------------------------
    # 9. INFORMATIONS DU MODÈLE ML
    # --------------------------------------------------------

    mocked_model_info.return_value = {
        "model_name": (
            "PredictAI Churn"
        ),
        "version": "1.0.0",
        "threshold": 0.45,
    }

    model_response = client.get(
        reverse(
            "api_predictions:model_info"
        )
    )

    assert (
        model_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        model_response.data[
            "model_name"
        ]
        == "PredictAI Churn"
    )

    assert (
        model_response.data[
            "model_version"
        ]
        == "1.0.0"
    )

    assert (
        model_response.data[
            "threshold"
        ]
        == pytest.approx(
            0.45
        )
    )

    # --------------------------------------------------------
    # 10. RÉVOCATION DU TOKEN
    # --------------------------------------------------------

    revoke_response = client.post(
        reverse(
            "api_accounts:token_revoke"
        ),
        {},
        format="json",
    )

    assert (
        revoke_response.status_code
        == status.HTTP_204_NO_CONTENT
    )

    # --------------------------------------------------------
    # 11. ANCIEN TOKEN REFUSÉ
    # --------------------------------------------------------

    forbidden_response = client.get(
        reverse(
            "api_current_user"
        )
    )

    assert (
        forbidden_response.status_code
        == status.HTTP_401_UNAUTHORIZED
    )

    assert (
        forbidden_response.data[
            "success"
        ]
        is False
    )


# ============================================================
# ISOLATION ENTRE UTILISATEURS
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_complete_api_user_isolation(
    mocked_predict,
):
    """
    Vérifie qu'un utilisateur A
    ne peut jamais consulter une
    prédiction créée par B.
    """

    password = "StrongPass123!"

    user_a = User.objects.create_user(
        email="user-a@test.com",
        password=password,
    )

    user_b = User.objects.create_user(
        email="user-b@test.com",
        password=password,
    )

    client_a = APIClient()
    client_b = APIClient()

    # --------------------------------------------------------
    # TOKEN A
    # --------------------------------------------------------

    token_a = obtain_token(
        client_a,
        user_a.email,
        password,
    )

    authenticate_client(
        client_a,
        token_a,
    )

    # --------------------------------------------------------
    # TOKEN B
    # --------------------------------------------------------

    token_b = obtain_token(
        client_b,
        user_b.email,
        password,
    )

    authenticate_client(
        client_b,
        token_b,
    )

    # --------------------------------------------------------
    # B CRÉE UNE PRÉDICTION
    # --------------------------------------------------------

    mocked_predict.return_value = (
        HIGH_RISK_RESULT
    )

    create_response = client_b.post(
        reverse(
            "api_predictions:predict"
        ),
        VALID_PAYLOAD,
        format="json",
    )

    assert (
        create_response.status_code
        == status.HTTP_201_CREATED
    )

    prediction_id = (
        create_response.data[
            "id"
        ]
    )

    # --------------------------------------------------------
    # B PEUT LA CONSULTER
    # --------------------------------------------------------

    owner_response = client_b.get(
        reverse(
            "api_predictions:prediction_detail",
            kwargs={
                "pk": prediction_id,
            },
        )
    )

    assert (
        owner_response.status_code
        == status.HTTP_200_OK
    )

    # --------------------------------------------------------
    # A NE PEUT PAS LA CONSULTER
    # --------------------------------------------------------

    unauthorized_response = (
        client_a.get(
            reverse(
                "api_predictions:prediction_detail",
                kwargs={
                    "pk": prediction_id,
                },
            )
        )
    )

    assert (
        unauthorized_response.status_code
        == status.HTTP_404_NOT_FOUND
    )

    assert (
        unauthorized_response.data[
            "success"
        ]
        is False
    )

    assert (
        unauthorized_response.data[
            "error"
        ][
            "code"
        ]
        == "not_found"
    )

    # --------------------------------------------------------
    # HISTORIQUE A VIDE
    # --------------------------------------------------------

    history_a = client_a.get(
        reverse(
            "api_predictions:prediction_list"
        )
    )

    assert (
        history_a.status_code
        == status.HTTP_200_OK
    )

    assert (
        history_a.data[
            "count"
        ]
        == 0
    )

    # --------------------------------------------------------
    # HISTORIQUE B CONTIENT LA PRÉDICTION
    # --------------------------------------------------------

    history_b = client_b.get(
        reverse(
            "api_predictions:prediction_list"
        )
    )

    assert (
        history_b.status_code
        == status.HTTP_200_OK
    )

    assert (
        history_b.data[
            "count"
        ]
        == 1
    )


# ============================================================
# CONTRAT D'ERREUR DANS UN PARCOURS RÉEL
# ============================================================


@pytest.mark.django_db
def test_api_validation_error_in_authenticated_flow():
    """
    Vérifie qu'après une vraie connexion
    par token, une requête invalide utilise
    toujours le contrat d'erreur PredictAI.
    """

    email = (
        "validation-flow@test.com"
    )

    password = (
        "StrongPass123!"
    )

    User.objects.create_user(
        email=email,
        password=password,
    )

    client = APIClient()

    token = obtain_token(
        client,
        email,
        password,
    )

    authenticate_client(
        client,
        token,
    )

    invalid_payload = (
        VALID_PAYLOAD.copy()
    )

    invalid_payload.pop(
        "gender"
    )

    response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        invalid_payload,
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_400_BAD_REQUEST
    )

    assert (
        response.data[
            "success"
        ]
        is False
    )

    assert (
        response.data[
            "error"
        ][
            "status_code"
        ]
        == 400
    )

    assert (
        response.data[
            "error"
        ][
            "code"
        ]
        == "validation_error"
    )

    assert (
        "gender"
        in response.data[
            "error"
        ][
            "details"
        ]
    )

    assert (
        Prediction.objects.count()
        == 0
    )


# ============================================================
# CRÉATION + FILTRES DANS LE MÊME PARCOURS
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_api_created_predictions_can_be_filtered(
    mocked_predict,
):
    """
    Crée deux vraies entrées via l'API,
    puis vérifie les filtres de l'historique.
    """

    email = "filters-flow@test.com"
    password = "StrongPass123!"

    User.objects.create_user(
        email=email,
        password=password,
    )

    client = APIClient()

    token = obtain_token(
        client,
        email,
        password,
    )

    authenticate_client(
        client,
        token,
    )

    # La première requête donnera un
    # risque élevé et la seconde un
    # risque faible.
    mocked_predict.side_effect = [
        HIGH_RISK_RESULT,
        LOW_RISK_RESULT,
    ]

    # --------------------------------------------------------
    # PRÉDICTION 1
    # --------------------------------------------------------

    first_response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        VALID_PAYLOAD,
        format="json",
    )

    assert (
        first_response.status_code
        == status.HTTP_201_CREATED
    )

    # --------------------------------------------------------
    # PRÉDICTION 2
    # --------------------------------------------------------

    second_payload = (
        VALID_PAYLOAD.copy()
    )

    second_payload[
        "tenure"
    ] = 48

    second_response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        second_payload,
        format="json",
    )

    assert (
        second_response.status_code
        == status.HTTP_201_CREATED
    )

    assert (
        Prediction.objects.count()
        == 2
    )

    # --------------------------------------------------------
    # FILTRE RISQUE ÉLEVÉ
    # --------------------------------------------------------

    high_response = client.get(
        reverse(
            "api_predictions:prediction_list"
        ),
        {
            "risk_level": "high",
        },
    )

    assert (
        high_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        high_response.data[
            "count"
        ]
        == 1
    )

    assert (
        high_response.data[
            "results"
        ][0][
            "risk_level"
        ]
        == "high"
    )

    # --------------------------------------------------------
    # FILTRE RISQUE FAIBLE
    # --------------------------------------------------------

    low_response = client.get(
        reverse(
            "api_predictions:prediction_list"
        ),
        {
            "risk_level": "low",
        },
    )

    assert (
        low_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        low_response.data[
            "count"
        ]
        == 1
    )

    assert (
        low_response.data[
            "results"
        ][0][
            "risk_level"
        ]
        == "low"
    )

    # --------------------------------------------------------
    # FILTRE CHURN
    # --------------------------------------------------------

    churn_response = client.get(
        reverse(
            "api_predictions:prediction_list"
        ),
        {
            "prediction": "1",
        },
    )

    assert (
        churn_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        churn_response.data[
            "count"
        ]
        == 1
    )

    assert (
        churn_response.data[
            "results"
        ][0][
            "prediction"
        ]
        == 1
    )

    # --------------------------------------------------------
    # FILTRE NO CHURN
    # --------------------------------------------------------

    no_churn_response = client.get(
        reverse(
            "api_predictions:prediction_list"
        ),
        {
            "prediction": "0",
        },
    )

    assert (
        no_churn_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        no_churn_response.data[
            "count"
        ]
        == 1
    )

    assert (
        no_churn_response.data[
            "results"
        ][0][
            "prediction"
        ]
        == 0
    )


# ============================================================
# ENDPOINTS PUBLICS
# ============================================================


@pytest.mark.django_db
def test_api_public_metadata_available_without_token():
    """
    La racine et la documentation doivent
    rester accessibles sans authentification.
    """

    client = APIClient()

    # --------------------------------------------------------
    # RACINE API
    # --------------------------------------------------------

    root_response = client.get(
        reverse(
            "api_root"
        )
    )

    assert (
        root_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        root_response.data[
            "name"
        ]
        == "PredictAI REST API"
    )

    assert (
        root_response.data[
            "version"
        ]
        == "v1"
    )

    # --------------------------------------------------------
    # DOCUMENTATION
    # --------------------------------------------------------

    docs_response = client.get(
        reverse(
            "api_docs"
        )
    )

    assert (
        docs_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        docs_response.data[
            "api"
        ][
            "version"
        ]
        == "v1"
    )

    assert (
        "authentication"
        in docs_response.data
    )

    assert (
        "endpoints"
        in docs_response.data
    )

    assert (
        "prediction_payload"
        in docs_response.data
    )