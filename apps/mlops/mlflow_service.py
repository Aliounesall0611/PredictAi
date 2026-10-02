from __future__ import annotations

from typing import Any

import mlflow
from django.conf import settings
from mlflow.tracking import MlflowClient


class MLflowRegistryError(
    RuntimeError
):
    pass


# ============================================================
# CLIENT
# ============================================================


def get_mlflow_client():
    tracking_uri = str(
        settings.MLFLOW_TRACKING_URI
    )

    mlflow.set_tracking_uri(
        tracking_uri
    )

    return MlflowClient(
        tracking_uri=(
            tracking_uri
        )
    )


# ============================================================
# VERSION ACTIVE
# ============================================================


def get_alias_version(
    *,
    client=None,
) -> str | None:
    """
    Retourne la version actuellement ciblée
    par l'alias configuré, normalement champion.
    """

    if client is None:
        client = (
            get_mlflow_client()
        )

    try:
        result = (
            client
            .get_model_version_by_alias(
                (
                    settings
                    .MLFLOW_REGISTERED_MODEL_NAME
                ),
                (
                    settings
                    .MLFLOW_REGISTERED_MODEL_ALIAS
                ),
            )
        )

    except Exception:
        return None

    return str(
        result.version
    )


# ============================================================
# LISTE DES VERSIONS
# ============================================================


def _version_sort_key(
    item,
):
    try:
        return int(
            item[
                "version"
            ]
        )

    except (
        TypeError,
        ValueError,
    ):
        return 0


def get_registry_snapshot() -> dict[
    str,
    Any,
]:
    """
    État du Registry MLflow.

    Une panne MLflow ne fait jamais tomber
    la page d'administration Django.
    """

    model_name = (
        settings
        .MLFLOW_REGISTERED_MODEL_NAME
    )

    alias = (
        settings
        .MLFLOW_REGISTERED_MODEL_ALIAS
    )

    try:
        client = (
            get_mlflow_client()
        )

        raw_versions = (
            client
            .search_model_versions(
                (
                    f"name='{model_name}'"
                )
            )
        )

        active_version = (
            get_alias_version(
                client=client
            )
        )

        versions = []

        for version in raw_versions:
            aliases = list(
                getattr(
                    version,
                    "aliases",
                    [],
                )
                or []
            )

            version_number = str(
                version.version
            )

            versions.append(
                {
                    "version": (
                        version_number
                    ),
                    "run_id": str(
                        getattr(
                            version,
                            "run_id",
                            "",
                        )
                        or ""
                    ),
                    "source": str(
                        getattr(
                            version,
                            "source",
                            "",
                        )
                        or ""
                    ),
                    "status": str(
                        getattr(
                            version,
                            "status",
                            "",
                        )
                        or ""
                    ),
                    "aliases": aliases,
                    "is_active": (
                        version_number
                        == active_version
                    ),
                }
            )

        versions.sort(
            key=(
                _version_sort_key
            ),
            reverse=True,
        )

        return {
            "available": True,
            "error": "",
            "tracking_uri": (
                settings
                .MLFLOW_TRACKING_URI
            ),
            "model_name": (
                model_name
            ),
            "alias": alias,
            "active_version": (
                active_version
            ),
            "versions": versions,
        }

    except Exception as exc:
        return {
            "available": False,
            "error": str(
                exc
            ),
            "tracking_uri": (
                settings
                .MLFLOW_TRACKING_URI
            ),
            "model_name": (
                model_name
            ),
            "alias": alias,
            "active_version": None,
            "versions": [],
        }


# ============================================================
# PROMOTION / ROLLBACK
# ============================================================


def promote_model_version(
    *,
    version: str,
) -> dict[str, str | None]:
    """
    Place l'alias configuré sur une version.

    La même fonction permet donc :
    - une promotion ;
    - un rollback.
    """

    clean_version = str(
        version
        or ""
    ).strip()

    if (
        not clean_version
        or not clean_version.isdigit()
        or int(
            clean_version
        ) <= 0
    ):
        raise MLflowRegistryError(
            "Version MLflow invalide."
        )

    model_name = (
        settings
        .MLFLOW_REGISTERED_MODEL_NAME
    )

    alias = (
        settings
        .MLFLOW_REGISTERED_MODEL_ALIAS
    )

    try:
        client = (
            get_mlflow_client()
        )

        # Vérification d'existence.
        client.get_model_version(
            name=model_name,
            version=clean_version,
        )

        previous_version = (
            get_alias_version(
                client=client
            )
        )

        client.set_registered_model_alias(
            name=model_name,
            alias=alias,
            version=clean_version,
        )

        return {
            "model_name": (
                model_name
            ),
            "alias": alias,
            "previous_version": (
                previous_version
            ),
            "version": (
                clean_version
            ),
        }

    except MLflowRegistryError:
        raise

    except Exception as exc:
        raise MLflowRegistryError(
            (
                "Impossible de modifier "
                "l'alias MLflow."
            )
        ) from exc