from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import (
    finders,
)
from django.template.loader import (
    get_template,
)


# ============================================================
# OUTILS
# ============================================================


def read_template(
    relative_path,
):
    path = (
        Path(
            settings.BASE_DIR
        )
        / "templates"
        / relative_path
    )

    assert (
        path.exists()
    ), (
        f"Template introuvable : "
        f"{path}"
    )

    return path.read_text(
        encoding="utf-8"
    )


def read_static(
    relative_path,
):
    path = (
        finders.find(
            relative_path
        )
    )

    assert path, (
        f"Fichier statique "
        f"introuvable : "
        f"{relative_path}"
    )

    return Path(
        path
    ).read_text(
        encoding="utf-8"
    )


# ============================================================
# BASE TEMPLATE
# ============================================================


def test_base_template_compiles():
    template = get_template(
        "base.html"
    )

    assert template is not None


def test_base_has_french_language():
    source = read_template(
        "base.html"
    )

    assert (
        'lang="fr"'
        in source
    )


def test_base_has_responsive_viewport():
    source = read_template(
        "base.html"
    )

    assert (
        'name="viewport"'
        in source
    )

    assert (
        "width=device-width"
        in source
    )


# ============================================================
# SKIP LINK
# ============================================================


def test_base_has_skip_link():
    source = read_template(
        "base.html"
    )

    assert (
        'href="#main-content"'
        in source
    )

    assert (
        "pa-skip-link"
        in source
    )


def test_main_content_can_receive_focus():
    source = read_template(
        "base.html"
    )

    assert (
        'id="main-content"'
        in source
    )

    assert (
        'tabindex="-1"'
        in source
    )


# ============================================================
# LIVE REGION
# ============================================================


def test_base_has_global_live_region():
    source = read_template(
        "base.html"
    )

    assert (
        'id="global-live-region"'
        in source
    )

    assert (
        'aria-live="polite"'
        in source
    )


# ============================================================
# PHASE 15 ASSETS
# ============================================================


def test_base_loads_ux_stylesheet():
    source = read_template(
        "base.html"
    )

    assert (
        "css/ux.css"
        in source
    )


def test_base_loads_ux_javascript():
    source = read_template(
        "base.html"
    )

    assert (
        "js/ux.js"
        in source
    )


# ============================================================
# NAVBAR
# ============================================================


def test_navbar_has_accessible_label():
    source = read_template(
        "partials/navbar.html"
    )

    assert (
        'aria-label="Navigation principale"'
        in source
    )


def test_navbar_toggler_is_accessible():
    source = read_template(
        "partials/navbar.html"
    )

    assert (
        'aria-controls="mainNavbar"'
        in source
    )

    assert (
        'aria-expanded="false"'
        in source
    )

    assert (
        (
            'aria-label='
            '"Ouvrir le menu de navigation"'
        )
        in source
    )


def test_navbar_uses_xl_breakpoint():
    source = read_template(
        "partials/navbar.html"
    )

    assert (
        "navbar-expand-xl"
        in source
    )


def test_navbar_contains_aria_current():
    source = read_template(
        "partials/navbar.html"
    )

    assert (
        'aria-current="page"'
        in source
    )


def test_mlops_menu_is_staff_protected():
    source = read_template(
        "partials/navbar.html"
    )

    assert (
        "{% if user.is_staff %}"
        in source
    )

    assert (
        "mlops:dashboard"
        in source
    )


# ============================================================
# FLASH MESSAGES
# ============================================================


def test_flash_messages_support_accessibility():
    source = read_template(
        "partials/flash_messages.html"
    )

    assert (
        "aria-live"
        in source
    )

    assert (
        'role="alert"'
        in source
    )

    assert (
        'role="status"'
        in source
    )

    assert (
        'aria-label="Fermer le message"'
        in source
    )


# ============================================================
# CSS ACCESSIBILITÉ
# ============================================================


def test_ux_css_exists():
    source = read_static(
        "css/ux.css"
    )

    assert (
        "PREDICTAI"
        in source
    )


def test_ux_css_has_focus_visible():
    source = read_static(
        "css/ux.css"
    )

    assert (
        ":focus-visible"
        in source
    )


def test_ux_css_supports_reduced_motion():
    source = read_static(
        "css/ux.css"
    )

    assert (
        "prefers-reduced-motion"
        in source
    )


def test_ux_css_supports_forced_colors():
    source = read_static(
        "css/ux.css"
    )

    assert (
        "forced-colors"
        in source
    )


def test_ux_css_has_touch_target():
    source = read_static(
        "css/ux.css"
    )

    assert (
        "--pa-control-min-height: 44px"
        in source
    )


def test_ux_css_has_mobile_breakpoint():
    source = read_static(
        "css/ux.css"
    )

    assert (
        "max-width: 767.98px"
        in source
    )


def test_ux_css_has_table_accessibility():
    source = read_static(
        "css/ux.css"
    )

    assert (
        ".table-responsive:focus-visible"
        in source
    )


# ============================================================
# JAVASCRIPT ACCESSIBILITÉ
# ============================================================


def test_ux_javascript_exists():
    source = read_static(
        "js/ux.js"
    )

    assert (
        "PredictAIUX"
        in source
    )


def test_ux_javascript_handles_tables():
    source = read_static(
        "js/ux.js"
    )

    assert (
        "enhanceResponsiveTables"
        in source
    )

    assert (
        'tabindex'
        in source
    )


def test_ux_javascript_handles_invalid_fields():
    source = read_static(
        "js/ux.js"
    )

    assert (
        "enhanceInvalidFields"
        in source
    )

    assert (
        "aria-describedby"
        in source
    )

    assert (
        "aria-invalid"
        in source
    )


def test_ux_javascript_handles_plotly_resize():
    source = read_static(
        "js/ux.js"
    )

    assert (
        "Plotly.Plots.resize"
        in source
    )


def test_ux_javascript_has_live_announcer():
    source = read_static(
        "js/ux.js"
    )

    assert (
        "global-live-region"
        in source
    )

    assert (
        "announce"
        in source
    )