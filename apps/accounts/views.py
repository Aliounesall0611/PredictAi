from django.contrib import messages
from django.contrib.auth import (
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.decorators import (
    login_required,
)
from django.db.models import Max
from django.shortcuts import (
    redirect,
    render,
)
from django.utils.http import (
    url_has_allowed_host_and_scheme,
)
from django.views.decorators.cache import (
    never_cache,
)
from django.views.decorators.http import (
    require_POST,
)

from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)

from .forms import (
    AccountPasswordChangeForm,
    LoginForm,
    ProfileUpdateForm,
    RegisterForm,
)


def get_profile_context(
    request,
    profile_form=None,
    password_form=None,
):
    """
    Construit les données communes
    à la page Profil.
    """

    user = request.user

    predictions = (
        Prediction.objects.filter(
            user=user
        )
    )

    batches = (
        PredictionBatch.objects.filter(
            user=user
        )
    )

    prediction_stats = (
        predictions.aggregate(
            last_prediction=Max(
                "created_at"
            )
        )
    )

    batch_stats = (
        batches.aggregate(
            last_batch=Max(
                "created_at"
            )
        )
    )

    last_prediction = (
        prediction_stats[
            "last_prediction"
        ]
    )

    last_batch = (
        batch_stats[
            "last_batch"
        ]
    )

    activity_dates = [
        date
        for date in (
            last_prediction,
            last_batch,
        )
        if date is not None
    ]

    last_activity = (
        max(activity_dates)
        if activity_dates
        else None
    )

    if profile_form is None:
        profile_form = (
            ProfileUpdateForm(
                instance=user
            )
        )

    if password_form is None:
        password_form = (
            AccountPasswordChangeForm(
                user=user
            )
        )

    return {
        "profile_form": profile_form,
        "password_form": password_form,
        "total_predictions": (
            predictions.count()
        ),
        "individual_predictions": (
            predictions.filter(
                batch__isnull=True
            ).count()
        ),
        "batch_predictions": (
            predictions.filter(
                batch__isnull=False
            ).count()
        ),
        "total_batches": (
            batches.count()
        ),
        "last_activity": (
            last_activity
        ),
    }


@never_cache
def register_view(request):
    """
    Permet à un nouvel utilisateur
    de créer un compte PredictAI.
    """

    if request.user.is_authenticated:
        return redirect(
            "dashboard:dashboard"
        )

    if request.method == "POST":
        form = RegisterForm(
            request.POST
        )

        if form.is_valid():
            user = form.save()

            login(
                request,
                user,
            )

            return redirect(
                "dashboard:dashboard"
            )

    else:
        form = RegisterForm()

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
        },
    )


@never_cache
def login_view(request):
    """
    Authentifie un utilisateur avec
    son adresse e-mail et son mot de passe.
    """

    if request.user.is_authenticated:
        return redirect(
            "dashboard:dashboard"
        )

    next_url = (
        request.POST.get("next")
        or request.GET.get("next")
    )

    if request.method == "POST":
        form = LoginForm(
            request,
            data=request.POST,
        )

        if form.is_valid():
            user = form.get_user()

            login(
                request,
                user,
            )

            if (
                next_url
                and url_has_allowed_host_and_scheme(
                    url=next_url,
                    allowed_hosts={
                        request.get_host()
                    },
                    require_https=(
                        request.is_secure()
                    ),
                )
            ):
                return redirect(
                    next_url
                )

            return redirect(
                "dashboard:dashboard"
            )

    else:
        form = LoginForm(
            request
        )

    return render(
        request,
        "accounts/login.html",
        {
            "form": form,
            "next": next_url,
        },
    )


@never_cache
@login_required
def profile_view(request):
    """
    Affiche et permet de modifier
    les informations du compte courant.
    """

    if request.method == "POST":
        profile_form = (
            ProfileUpdateForm(
                request.POST,
                instance=request.user,
            )
        )

        if profile_form.is_valid():
            profile_form.save()

            messages.success(
                request,
                (
                    "Vos informations ont été "
                    "mises à jour avec succès."
                ),
            )

            return redirect(
                "accounts:profile"
            )

    else:
        profile_form = (
            ProfileUpdateForm(
                instance=request.user
            )
        )

    context = get_profile_context(
        request,
        profile_form=profile_form,
    )

    return render(
        request,
        "accounts/profile.html",
        context,
    )


@never_cache
@login_required
@require_POST
def change_password_view(request):
    """
    Modifie le mot de passe du compte courant
    en demandant obligatoirement l'ancien
    mot de passe.
    """

    password_form = (
        AccountPasswordChangeForm(
            user=request.user,
            data=request.POST,
        )
    )

    if password_form.is_valid():
        user = password_form.save()

        update_session_auth_hash(
            request,
            user,
        )

        messages.success(
            request,
            (
                "Votre mot de passe a été "
                "modifié avec succès."
            ),
        )

        return redirect(
            "accounts:profile"
        )

    context = get_profile_context(
        request,
        password_form=password_form,
    )

    return render(
        request,
        "accounts/profile.html",
        context,
    )


@never_cache
@require_POST
def logout_view(request):
    """
    Déconnecte complètement
    l'utilisateur courant.
    """

    logout(request)

    response = redirect(
        "accounts:login"
    )

    response[
        "Cache-Control"
    ] = (
        "no-store, no-cache, "
        "must-revalidate, max-age=0"
    )

    response[
        "Pragma"
    ] = "no-cache"

    response[
        "Expires"
    ] = "0"

    return response