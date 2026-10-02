from __future__ import annotations

import hashlib
import time

from django.conf import settings
from django.core.cache import cache
from django.http import (
    HttpResponse,
    JsonResponse,
)
from django.utils.deprecation import (
    MiddlewareMixin,
)


# ============================================================
# OUTILS
# ============================================================


def _is_api_request(
    request,
) -> bool:
    return request.path.startswith(
        "/api/"
    )


def _get_client_ip(
    request,
) -> str:
    """
    REMOTE_ADDR est utilisé par défaut.

    X-Forwarded-For n'est accepté que lorsque
    PredictAI est explicitement configuré
    derrière un proxy de confiance.
    """

    trust_proxy = getattr(
        settings,
        "PREDICTAI_TRUST_PROXY_HEADERS",
        False,
    )

    if trust_proxy:
        forwarded_for = (
            request.META.get(
                "HTTP_X_FORWARDED_FOR",
                "",
            )
        )

        if forwarded_for:
            return (
                forwarded_for
                .split(",")[0]
                .strip()
            )

    return str(
        request.META.get(
            "REMOTE_ADDR",
            "unknown",
        )
        or "unknown"
    )


# ============================================================
# HEADERS DE SÉCURITÉ
# ============================================================


class PredictAISecurityHeadersMiddleware:
    """
    Ajoute les headers de sécurité qui ne sont
    pas directement couverts par Django.

    La CSP est en mode Report-Only par défaut
    afin de ne pas casser Plotly, Bootstrap ou
    les scripts inline existants.
    """

    def __init__(
        self,
        get_response,
    ):
        self.get_response = (
            get_response
        )

    def __call__(
        self,
        request,
    ):
        response = (
            self.get_response(
                request
            )
        )

        response.setdefault(
            "Permissions-Policy",
            (
                "camera=(), "
                "microphone=(), "
                "geolocation=(), "
                "payment=(), "
                "usb=()"
            ),
        )

        response.setdefault(
            (
                "X-Permitted-"
                "Cross-Domain-Policies"
            ),
            "none",
        )

        response.setdefault(
            "Cross-Origin-Resource-Policy",
            "same-origin",
        )

        csp_enabled = getattr(
            settings,
            "PREDICTAI_CSP_ENABLED",
            True,
        )

        if csp_enabled:
            csp_policy = getattr(
                settings,
                "PREDICTAI_CSP_POLICY",
                "",
            )

            if csp_policy:
                report_only = getattr(
                    settings,
                    (
                        "PREDICTAI_CSP_"
                        "REPORT_ONLY"
                    ),
                    True,
                )

                header_name = (
                    (
                        "Content-Security-"
                        "Policy-Report-Only"
                    )
                    if report_only
                    else (
                        "Content-Security-"
                        "Policy"
                    )
                )

                response.setdefault(
                    header_name,
                    csp_policy,
                )

        return response


# ============================================================
# LIMITE GLOBALE DE REQUÊTE
# ============================================================


class RequestSizeLimitMiddleware:
    """
    Refuse les requêtes anormalement volumineuses
    avant que Django ne charge leur contenu.

    Les formulaires MLOps continuent d'appliquer
    leur propre limite plus stricte.
    """

    METHODS_WITH_BODY = {
        "POST",
        "PUT",
        "PATCH",
    }

    def __init__(
        self,
        get_response,
    ):
        self.get_response = (
            get_response
        )

    def __call__(
        self,
        request,
    ):
        if (
            request.method
            in self.METHODS_WITH_BODY
        ):
            raw_length = (
                request.META.get(
                    "CONTENT_LENGTH"
                )
            )

            if raw_length:
                try:
                    content_length = int(
                        raw_length
                    )

                except (
                    TypeError,
                    ValueError,
                ):
                    content_length = 0

                max_bytes = int(
                    getattr(
                        settings,
                        (
                            "PREDICTAI_MAX_"
                            "REQUEST_BYTES"
                        ),
                        30
                        * 1024
                        * 1024,
                    )
                )

                if (
                    content_length
                    > max_bytes
                ):
                    return (
                        self._too_large(
                            request
                        )
                    )

        return self.get_response(
            request
        )

    @staticmethod
    def _too_large(
        request,
    ):
        if _is_api_request(
            request
        ):
            response = (
                JsonResponse(
                    {
                        "detail": (
                            "La requête "
                            "est trop volumineuse."
                        )
                    },
                    status=413,
                )
            )

        else:
            response = HttpResponse(
                (
                    "La requête est "
                    "trop volumineuse."
                ),
                status=413,
                content_type=(
                    "text/plain; "
                    "charset=utf-8"
                ),
            )

        response[
            "Cache-Control"
        ] = "no-store"

        return response


# ============================================================
# RATE LIMITING
# ============================================================


class PredictAIRateLimitMiddleware(
    MiddlewareMixin
):
    """
    Rate limiting ciblé sur les actions
    sensibles.

    Le middleware utilise le cache Django.

    Exemple de clé de configuration :
        accounts:login
        accounts:register
        predictions:predict
        predictions:batch
        mlops:retrain
    """

    SAFE_METHODS = {
        "GET",
        "HEAD",
        "OPTIONS",
    }

    def process_view(
        self,
        request,
        view_func,
        view_args,
        view_kwargs,
    ):
        if not getattr(
            settings,
            "PREDICTAI_RATE_LIMIT_ENABLED",
            False,
        ):
            return None

        if (
            request.method
            in self.SAFE_METHODS
        ):
            return None

        resolver_match = (
            request.resolver_match
        )

        if resolver_match is None:
            return None

        namespace = (
            resolver_match.namespace
            or ""
        )

        url_name = (
            resolver_match.url_name
            or ""
        )

        route_name = (
            f"{namespace}:{url_name}"
            if namespace
            else url_name
        )

        rules = getattr(
            settings,
            "PREDICTAI_RATE_LIMITS",
            {},
        )

        rule = rules.get(
            route_name
        )

        if not rule:
            return None

        limit = int(
            rule.get(
                "limit",
                10,
            )
        )

        window = int(
            rule.get(
                "window",
                60,
            )
        )

        if (
            limit <= 0
            or window <= 0
        ):
            return None

        identity = (
            self._identity(
                request
            )
        )

        bucket = int(
            time.time()
            // window
        )

        raw_key = (
            f"{route_name}:"
            f"{identity}:"
            f"{bucket}"
        )

        digest = (
            hashlib.sha256(
                raw_key.encode(
                    "utf-8"
                )
            )
            .hexdigest()
        )

        cache_key = (
            "predictai:"
            "rate-limit:"
            f"{digest}"
        )

        try:
            created = cache.add(
                cache_key,
                1,
                timeout=(
                    window + 1
                ),
            )

            if created:
                current = 1

            else:
                current = (
                    cache.incr(
                        cache_key
                    )
                )

        except Exception:
            # Fail-open :
            # une panne de cache ne doit pas
            # couper toute l'application.
            return None

        remaining = max(
            limit - current,
            0,
        )

        request._predictai_rate_limit = {
            "limit": limit,
            "remaining": remaining,
            "window": window,
        }

        if current <= limit:
            return None

        return self._limited_response(
            request=request,
            window=window,
        )

    def process_response(
        self,
        request,
        response,
    ):
        information = getattr(
            request,
            "_predictai_rate_limit",
            None,
        )

        if information:
            response[
                "X-RateLimit-Limit"
            ] = str(
                information[
                    "limit"
                ]
            )

            response[
                "X-RateLimit-Remaining"
            ] = str(
                information[
                    "remaining"
                ]
            )

        return response

    @staticmethod
    def _identity(
        request,
    ) -> str:
        user = getattr(
            request,
            "user",
            None,
        )

        if (
            user is not None
            and getattr(
                user,
                "is_authenticated",
                False,
            )
        ):
            return (
                f"user:{user.pk}"
            )

        return (
            "ip:"
            + _get_client_ip(
                request
            )
        )

    @staticmethod
    def _limited_response(
        *,
        request,
        window,
    ):
        message = (
            "Trop de requêtes. "
            "Réessayez dans quelques instants."
        )

        if _is_api_request(
            request
        ):
            response = (
                JsonResponse(
                    {
                        "detail": (
                            message
                        )
                    },
                    status=429,
                )
            )

        else:
            response = HttpResponse(
                message,
                status=429,
                content_type=(
                    "text/plain; "
                    "charset=utf-8"
                ),
            )

        response[
            "Retry-After"
        ] = str(
            window
        )

        response[
            "Cache-Control"
        ] = "no-store"

        return response