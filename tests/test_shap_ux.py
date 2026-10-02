from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DETAIL_TEMPLATE = (
    PROJECT_ROOT
    / "templates"
    / "predictions"
    / "detail.html"
)

PREDICT_TEMPLATE = (
    PROJECT_ROOT
    / "templates"
    / "predictions"
    / "predict.html"
)


def read_template(path):
    return path.read_text(
        encoding="utf-8"
    )


def normalize_html(content):
    """
    Simplifie les espaces afin que les tests
    restent stables même si le HTML est
    formaté sur plusieurs lignes.
    """
    return " ".join(
        content.split()
    )


def test_detail_explains_relative_influence():
    content = normalize_html(
        read_template(
            DETAIL_TEMPLATE
        )
    )

    assert (
        "Influence relative"
        in content
    )

    assert (
        "ne correspond pas à une "
        "variation équivalente de la "
        "probabilité de départ"
        in content
    )


def test_predict_explains_relative_influence():
    content = normalize_html(
        read_template(
            PREDICT_TEMPLATE
        )
    )

    assert (
        "Influence relative"
        in content
    )

    assert (
        "ne correspond pas à une "
        "variation équivalente de la "
        "probabilité de départ"
        in content
    )


def test_shap_explanation_is_non_causal():
    detail = normalize_html(
        read_template(
            DETAIL_TEMPLATE
        )
    )

    predict = normalize_html(
        read_template(
            PREDICT_TEMPLATE
        )
    )

    expected_text = (
        "ils ne prouvent pas qu'un "
        "facteur cause le départ du client"
    )

    assert expected_text in detail
    assert expected_text in predict


def test_shap_progressbars_have_accessible_value_text():
    detail = read_template(
        DETAIL_TEMPLATE
    )

    predict = read_template(
        PREDICT_TEMPLATE
    )

    expected_attribute = (
        'aria-valuetext="'
        '{{ factor.'
        'contribution_share_percent'
        '|floatformat:1 }} '
        "pour cent d'influence relative"
        '"'
    )

    assert (
        expected_attribute
        in detail
    )

    assert (
        expected_attribute
        in predict
    )


def test_shap_method_is_explained_to_user():
    detail = normalize_html(
        read_template(
            DETAIL_TEMPLATE
        )
    )

    predict = normalize_html(
        read_template(
            PREDICT_TEMPLATE
        )
    )

    assert (
        "Méthode SHAP"
        in detail
    )

    assert (
        "Méthode SHAP"
        in predict
    )

    expected_title = (
        "Méthode utilisée pour "
        "expliquer la prédiction"
    )

    assert expected_title in detail
    assert expected_title in predict


def test_shap_direction_is_not_conveyed_by_color_only():
    detail = read_template(
        DETAIL_TEMPLATE
    )

    predict = read_template(
        PREDICT_TEMPLATE
    )

    # Le texte métier accompagne les couleurs
    # et les icônes de direction.
    assert (
        "{{ factor.direction_label }}"
        in detail
    )

    assert (
        "{{ factor.direction_label }}"
        in predict
    )

    # Les icônes décoratives ne sont pas
    # annoncées inutilement aux lecteurs
    # d'écran.
    assert (
        'aria-hidden="true"'
        in detail
    )

    assert (
        'aria-hidden="true"'
        in predict
    )