from django.urls import reverse


def test_home_page_is_accessible(client):
    """
    La page d'accueil doit répondre correctement.
    """

    response = client.get(
        reverse("core:home")
    )

    assert response.status_code == 200


def test_home_page_contains_product_name(client):
    """
    La page d'accueil doit présenter le nom PredictAI.
    """

    response = client.get(
        reverse("core:home")
    )

    assert "PredictAI" in response.content.decode()