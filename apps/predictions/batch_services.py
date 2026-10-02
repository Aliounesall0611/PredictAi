import csv
import io

from django.db import transaction
from django.utils import timezone

from apps.ml_engine.exceptions import (
    InvalidPredictionInputError,
    MLEngineError,
)
from apps.ml_engine.services import (
    predict_churn,
)

from .explanation_services import (
    build_prediction_explanation_snapshot,
)
from .forms import ChurnPredictionForm
from .models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# CONFIGURATION
# ============================================================


REQUIRED_COLUMNS = [
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
]


MAX_BATCH_ROWS = 1000


# ============================================================
# EXCEPTIONS
# ============================================================


class BatchProcessingError(Exception):
    """
    Erreur permanente liée au traitement
    d'un fichier Batch.

    Exemples :
    - CSV invalide ;
    - fichier absent ;
    - colonnes incorrectes.
    """


class BatchRetryableError(
    BatchProcessingError
):
    """
    Erreur potentiellement temporaire.

    Celery peut retenter automatiquement
    le traitement.
    """


# ============================================================
# NIVEAU DE RISQUE
# ============================================================


def get_risk_level(
    probability,
):
    """
    Convertit la probabilité calculée
    en niveau de risque d'affichage.
    """

    if probability < 0.30:
        return Prediction.RISK_LOW

    if probability < 0.60:
        return Prediction.RISK_MEDIUM

    return Prediction.RISK_HIGH


# ============================================================
# LECTURE DU CSV
# ============================================================


def decode_csv_file(
    uploaded_file,
):
    """
    Lit un fichier CSV en UTF-8.

    utf-8-sig permet également de gérer
    les fichiers contenant un BOM Excel.
    """

    try:
        uploaded_file.seek(0)

        content = (
            uploaded_file.read()
        )

        if isinstance(
            content,
            str,
        ):
            return content

        return content.decode(
            "utf-8-sig"
        )

    except UnicodeDecodeError as exc:
        raise BatchProcessingError(
            "Le fichier CSV doit être "
            "encodé en UTF-8."
        ) from exc


# ============================================================
# NORMALISATION DES EN-TÊTES
# ============================================================


def normalize_headers(
    fieldnames,
):
    """
    Nettoie les espaces autour
    des noms de colonnes.
    """

    if not fieldnames:
        return []

    return [
        header.strip()
        for header in fieldnames
        if header
    ]


# ============================================================
# VALIDATION DES COLONNES
# ============================================================


def validate_headers(
    fieldnames,
):
    """
    Vérifie que les 19 colonnes nécessaires
    au modèle sont présentes.

    Les colonnes supplémentaires sont
    autorisées et seront ignorées.
    """

    normalized_headers = (
        normalize_headers(
            fieldnames
        )
    )

    if not normalized_headers:
        raise BatchProcessingError(
            "Le fichier CSV ne contient "
            "aucune colonne."
        )

    # --------------------------------------------------------
    # COLONNES DUPLIQUÉES
    # --------------------------------------------------------

    duplicates = {
        header
        for header
        in normalized_headers
        if (
            normalized_headers.count(
                header
            )
            > 1
        )
    }

    if duplicates:
        duplicate_text = ", ".join(
            sorted(
                duplicates
            )
        )

        raise BatchProcessingError(
            "Le fichier contient des "
            "colonnes dupliquées : "
            f"{duplicate_text}."
        )

    # --------------------------------------------------------
    # COLONNES MANQUANTES
    # --------------------------------------------------------

    missing_columns = [
        column
        for column
        in REQUIRED_COLUMNS
        if (
            column
            not in normalized_headers
        )
    ]

    if missing_columns:
        missing_text = ", ".join(
            missing_columns
        )

        raise BatchProcessingError(
            "Colonnes obligatoires "
            "manquantes : "
            f"{missing_text}."
        )

    return normalized_headers


# ============================================================
# PARSING DU CSV
# ============================================================


def parse_csv_content(
    csv_content,
):
    """
    Transforme le contenu CSV en une liste
    de lignes utilisables par PredictAI.
    """

    stream = io.StringIO(
        csv_content
    )

    reader = csv.DictReader(
        stream
    )

    validate_headers(
        reader.fieldnames
    )

    rows = []

    for raw_row in reader:
        normalized_row = {}

        for key, value in (
            raw_row.items()
        ):
            if key is None:
                continue

            normalized_key = (
                key.strip()
            )

            if not normalized_key:
                continue

            normalized_row[
                normalized_key
            ] = value

        rows.append(
            normalized_row
        )

    if not rows:
        raise BatchProcessingError(
            "Le fichier CSV ne contient "
            "aucun client."
        )

    if len(rows) > MAX_BATCH_ROWS:
        raise BatchProcessingError(
            "Cette version de PredictAI "
            "accepte au maximum "
            "1 000 clients par fichier."
        )

    return rows


# ============================================================
# NORMALISATION D'UNE LIGNE
# ============================================================


def normalize_row(
    row,
):
    """
    Conserve uniquement les variables
    nécessaires au modèle.

    Certaines valeurs du dataset IBM Telco
    sont également converties.
    """

    normalized = {}

    for column in REQUIRED_COLUMNS:
        value = row.get(
            column,
            "",
        )

        if isinstance(
            value,
            str,
        ):
            value = value.strip()

        # --------------------------------------------------
        # SENIOR CITIZEN
        # --------------------------------------------------
        #
        # Dataset IBM :
        # 0 / 1
        #
        # Formulaire PredictAI :
        # No / Yes
        # --------------------------------------------------

        if column == "SeniorCitizen":
            senior_mapping = {
                "0": "No",
                "1": "Yes",
            }

            value = senior_mapping.get(
                str(value),
                value,
            )

        normalized[
            column
        ] = value

    return normalized


# ============================================================
# FORMATAGE DES ERREURS
# ============================================================


def format_form_errors(
    form,
):
    """
    Transforme les erreurs Django Forms
    en texte lisible.
    """

    messages = []

    for field_name, errors in (
        form.errors.items()
    ):
        for error in errors:
            messages.append(
                (
                    f"{field_name}: "
                    f"{error}"
                )
            )

    return " | ".join(
        messages
    )


def format_batch_errors(
    error_messages,
):
    """
    Limite à 20 le nombre d'erreurs
    enregistrées dans le Batch.
    """

    if not error_messages:
        return ""

    error_text = "\n".join(
        error_messages[:20]
    )

    remaining_errors = (
        len(error_messages)
        - 20
    )

    if remaining_errors > 0:
        error_text += (
            "\n..."
            f"\n{remaining_errors} "
            "autre(s) erreur(s)."
        )

    return error_text


# ============================================================
# PRÉPARATION DU BATCH
# ============================================================


def prepare_batch_upload(
    *,
    uploaded_file,
    user,
):
    """
    Valide le CSV et sauvegarde son fichier.

    Aucun calcul ML n'est effectué ici.

    Le Batch est créé avec le statut PENDING.
    """

    # --------------------------------------------------------
    # VALIDATION DU CONTENU
    # --------------------------------------------------------

    csv_content = decode_csv_file(
        uploaded_file
    )

    rows = parse_csv_content(
        csv_content
    )

    # --------------------------------------------------------
    # RETOUR AU DÉBUT DU FICHIER
    # --------------------------------------------------------

    uploaded_file.seek(0)

    # --------------------------------------------------------
    # CRÉATION DU BATCH
    # --------------------------------------------------------

    batch = PredictionBatch(
        user=user,
        original_filename=(
            uploaded_file.name
        ),
        status=(
            PredictionBatch
            .STATUS_PENDING
        ),
        total_rows=len(
            rows
        ),

        # Premier battement de cœur.
        last_activity_at=(
            timezone.now()
        ),
    )

    # --------------------------------------------------------
    # SAUVEGARDE DU CSV SOURCE
    # --------------------------------------------------------

    batch.source_file.save(
        uploaded_file.name,
        uploaded_file,
        save=False,
    )

    batch.save()

    return batch


# ============================================================
# VERROUILLAGE / ANTI-DOUBLE TRAITEMENT
# ============================================================


def claim_batch_for_processing(
    batch_id,
):
    """
    Réserve atomiquement un Batch pour
    un worker Celery.

    Seul un Batch PENDING peut passer
    à PROCESSING.

    select_for_update() empêche deux workers
    de réclamer simultanément le même Batch.
    """

    try:
        with transaction.atomic():
            batch = (
                PredictionBatch.objects
                .select_for_update()
                .select_related(
                    "user"
                )
                .get(
                    pk=batch_id
                )
            )

            # ------------------------------------------------
            # BATCH DÉJÀ PRIS EN CHARGE
            # ------------------------------------------------

            if (
                batch.status
                != PredictionBatch
                .STATUS_PENDING
            ):
                return (
                    batch,
                    False,
                )

            # ------------------------------------------------
            # NETTOYAGE D'UNE TENTATIVE PRÉCÉDENTE
            # ------------------------------------------------

            batch.predictions.all().delete()

            batch.status = (
                PredictionBatch
                .STATUS_PROCESSING
            )

            batch.successful_rows = 0
            batch.failed_rows = 0

            batch.churn_count = 0
            batch.no_churn_count = 0

            batch.low_risk_count = 0
            batch.medium_risk_count = 0
            batch.high_risk_count = 0

            batch.error_message = ""
            batch.completed_at = None

            # Nouveau battement de cœur.
            batch.last_activity_at = (
                timezone.now()
            )

            batch.save(
                update_fields=[
                    "status",
                    "successful_rows",
                    "failed_rows",
                    "churn_count",
                    "no_churn_count",
                    "low_risk_count",
                    "medium_risk_count",
                    "high_risk_count",
                    "error_message",
                    "completed_at",
                    "last_activity_at",
                ]
            )

            return (
                batch,
                True,
            )

    except PredictionBatch.DoesNotExist as exc:
        raise BatchProcessingError(
            "Le lot de prédictions "
            "n'existe pas."
        ) from exc


# ============================================================
# SAUVEGARDE DE LA PROGRESSION
# ============================================================


def save_batch_progress(
    batch,
    *,
    successful_rows,
    failed_rows,
    churn_count,
    no_churn_count,
    low_risk_count,
    medium_risk_count,
    high_risk_count,
    error_messages,
):
    """
    Enregistre la progression après
    le traitement d'une ligne.

    last_activity_at joue le rôle
    de battement de cœur.

    Tant que cette date change régulièrement,
    le Batch est considéré actif.
    """

    batch.successful_rows = (
        successful_rows
    )

    batch.failed_rows = (
        failed_rows
    )

    batch.churn_count = (
        churn_count
    )

    batch.no_churn_count = (
        no_churn_count
    )

    batch.low_risk_count = (
        low_risk_count
    )

    batch.medium_risk_count = (
        medium_risk_count
    )

    batch.high_risk_count = (
        high_risk_count
    )

    batch.error_message = (
        format_batch_errors(
            error_messages
        )
    )

    # --------------------------------------------------------
    # BATTEMENT DE CŒUR
    # --------------------------------------------------------

    batch.last_activity_at = (
        timezone.now()
    )

    batch.save(
        update_fields=[
            "successful_rows",
            "failed_rows",
            "churn_count",
            "no_churn_count",
            "low_risk_count",
            "medium_risk_count",
            "high_risk_count",
            "error_message",
            "last_activity_at",
        ]
    )


# ============================================================
# RETRY
# ============================================================


def mark_batch_pending_for_retry(
    batch,
    message,
):
    """
    Replace le Batch en attente pour
    permettre une nouvelle tentative Celery.
    """

    batch.status = (
        PredictionBatch
        .STATUS_PENDING
    )

    batch.error_message = str(
        message
    )

    batch.completed_at = None

    # Le Batch vient d'avoir une activité.
    batch.last_activity_at = (
        timezone.now()
    )

    batch.save(
        update_fields=[
            "status",
            "error_message",
            "completed_at",
            "last_activity_at",
        ]
    )


# ============================================================
# ÉCHEC DÉFINITIF
# ============================================================


def mark_batch_failed(
    batch,
    message,
):
    """
    Marque définitivement un Batch
    comme échoué.
    """

    batch.status = (
        PredictionBatch
        .STATUS_FAILED
    )

    batch.error_message = str(
        message
    )

    batch.completed_at = (
        timezone.now()
    )

    # Dernière activité du Batch.
    batch.last_activity_at = (
        timezone.now()
    )

    batch.save(
        update_fields=[
            "status",
            "error_message",
            "completed_at",
            "last_activity_at",
        ]
    )


# ============================================================
# RÉCUPÉRATION D'UN BATCH BLOQUÉ
# ============================================================


def prepare_stale_batch_for_recovery(
    *,
    batch_id,
    stale_before,
):
    """
    Vérifie atomiquement qu'un Batch est
    réellement abandonné avant de le
    remettre en attente.

    Un Batch est considéré abandonné si :

    - il est PENDING ou PROCESSING ;
    - sa dernière activité est antérieure
      à stale_before.

    Une nouvelle vérification est faite
    sous verrou PostgreSQL afin d'éviter
    de récupérer un Batch encore actif.
    """

    try:
        with transaction.atomic():
            batch = (
                PredictionBatch.objects
                .select_for_update()
                .get(
                    pk=batch_id
                )
            )

            # ------------------------------------------------
            # STATUT NON RÉCUPÉRABLE
            # ------------------------------------------------

            if (
                batch.status
                not in {
                    PredictionBatch
                    .STATUS_PENDING,
                    PredictionBatch
                    .STATUS_PROCESSING,
                }
            ):
                return None

            # ------------------------------------------------
            # DERNIÈRE ACTIVITÉ
            # ------------------------------------------------

            last_activity = (
                batch.last_activity_at
                or batch.created_at
            )

            # Le Batch a eu une activité récente
            # entre la recherche et le verrouillage.
            if (
                last_activity
                > stale_before
            ):
                return None

            # ------------------------------------------------
            # REMISE EN ATTENTE
            # ------------------------------------------------

            batch.status = (
                PredictionBatch
                .STATUS_PENDING
            )

            batch.completed_at = None

            batch.last_activity_at = (
                timezone.now()
            )

            batch.error_message = (
                "Le traitement avait cessé "
                "de répondre. PredictAI a "
                "programmé une reprise "
                "automatique."
            )

            batch.save(
                update_fields=[
                    "status",
                    "completed_at",
                    "last_activity_at",
                    "error_message",
                ]
            )

            return batch

    except (
        PredictionBatch.DoesNotExist
    ):
        return None


# ============================================================
# SUPPRESSION DU CSV SOURCE
# ============================================================


def delete_batch_source_file(
    batch,
):
    """
    Supprime uniquement le fichier CSV
    source d'un Batch terminé.

    Le Batch lui-même et toutes les
    Prediction associées restent en base.
    """

    # --------------------------------------------------------
    # NE JAMAIS SUPPRIMER LE CSV
    # D'UN BATCH EN COURS
    # --------------------------------------------------------

    if not batch.is_finished:
        return False

    # --------------------------------------------------------
    # AUCUN FICHIER À SUPPRIMER
    # --------------------------------------------------------

    if not batch.source_file:
        return False

    # --------------------------------------------------------
    # SUPPRESSION PHYSIQUE
    # --------------------------------------------------------

    batch.source_file.delete(
        save=False
    )

    # --------------------------------------------------------
    # NETTOYAGE DU CHAMP EN BASE
    # --------------------------------------------------------

    batch.source_file = ""

    batch.save(
        update_fields=[
            "source_file",
        ]
    )

    return True


# ============================================================
# TRAITEMENT PRINCIPAL
# ============================================================


def process_batch(
    *,
    batch_id,
):
    """
    Traite un PredictionBatch.

    Cette fonction est appelée par Celery.

    Elle est protégée contre :
    - les doubles traitements ;
    - les erreurs temporaires ;
    - les erreurs définitives.
    """

    # --------------------------------------------------------
    # RÉSERVATION ATOMIQUE
    # --------------------------------------------------------

    (
        batch,
        should_process,
    ) = claim_batch_for_processing(
        batch_id
    )

    # --------------------------------------------------------
    # BATCH DÉJÀ PRIS EN CHARGE
    # --------------------------------------------------------

    if not should_process:
        return batch

    # --------------------------------------------------------
    # FICHIER SOURCE ABSENT
    # --------------------------------------------------------

    if not batch.source_file:
        message = (
            "Le fichier CSV source "
            "est introuvable."
        )

        mark_batch_failed(
            batch,
            message,
        )

        raise BatchProcessingError(
            message
        )

    try:
        # ====================================================
        # LECTURE DU FICHIER
        # ====================================================

        batch.source_file.open(
            "rb"
        )

        try:
            csv_content = (
                decode_csv_file(
                    batch.source_file
                )
            )

        finally:
            batch.source_file.close()

        # ====================================================
        # PARSING
        # ====================================================

        rows = parse_csv_content(
            csv_content
        )

        batch.total_rows = len(
            rows
        )

        # Lecture/parsing = activité.
        batch.last_activity_at = (
            timezone.now()
        )

        batch.save(
            update_fields=[
                "total_rows",
                "last_activity_at",
            ]
        )

        # ====================================================
        # COMPTEURS
        # ====================================================

        successful_rows = 0
        failed_rows = 0

        churn_count = 0
        no_churn_count = 0

        low_risk_count = 0
        medium_risk_count = 0
        high_risk_count = 0

        error_messages = []

        user = batch.user

        # ====================================================
        # TRAITEMENT LIGNE PAR LIGNE
        # ====================================================

        for (
            row_number,
            raw_row,
        ) in enumerate(
            rows,
            start=2,
        ):
            customer_data = (
                normalize_row(
                    raw_row
                )
            )

            form = ChurnPredictionForm(
                customer_data
            )

            # ------------------------------------------------
            # LIGNE INVALIDE
            # ------------------------------------------------

            if not form.is_valid():
                failed_rows += 1

                error_messages.append(
                    (
                        f"Ligne {row_number}: "
                        f"{format_form_errors(form)}"
                    )
                )

                save_batch_progress(
                    batch,
                    successful_rows=(
                        successful_rows
                    ),
                    failed_rows=(
                        failed_rows
                    ),
                    churn_count=(
                        churn_count
                    ),
                    no_churn_count=(
                        no_churn_count
                    ),
                    low_risk_count=(
                        low_risk_count
                    ),
                    medium_risk_count=(
                        medium_risk_count
                    ),
                    high_risk_count=(
                        high_risk_count
                    ),
                    error_messages=(
                        error_messages
                    ),
                )

                continue

            # ------------------------------------------------
            # DONNÉES NETTOYÉES
            # ------------------------------------------------

            cleaned_data = (
                form.cleaned_data.copy()
            )

            cleaned_data[
                "MonthlyCharges"
            ] = float(
                cleaned_data[
                    "MonthlyCharges"
                ]
            )

            cleaned_data[
                "TotalCharges"
            ] = float(
                cleaned_data[
                    "TotalCharges"
                ]
            )

            # ------------------------------------------------
            # PRÉDICTION + EXPLICATION SHAP
            # ------------------------------------------------

            try:
                prediction_result = (
                    predict_churn(
                        cleaned_data
                    )
                )

                explanation = (
                    build_prediction_explanation_snapshot(
                        customer_data=(
                            cleaned_data
                        ),
                        prediction_result=(
                            prediction_result
                        ),
                    )
                )

            # ------------------------------------------------
            # ERREUR PROPRE À UNE LIGNE
            # ------------------------------------------------

            except (
                InvalidPredictionInputError
            ) as exc:
                failed_rows += 1

                error_messages.append(
                    (
                        f"Ligne {row_number}: "
                        f"{exc}"
                    )
                )

                save_batch_progress(
                    batch,
                    successful_rows=(
                        successful_rows
                    ),
                    failed_rows=(
                        failed_rows
                    ),
                    churn_count=(
                        churn_count
                    ),
                    no_churn_count=(
                        no_churn_count
                    ),
                    low_risk_count=(
                        low_risk_count
                    ),
                    medium_risk_count=(
                        medium_risk_count
                    ),
                    high_risk_count=(
                        high_risk_count
                    ),
                    error_messages=(
                        error_messages
                    ),
                )

                continue

            # ------------------------------------------------
            # PANNE TEMPORAIRE DU MOTEUR ML / SHAP
            # ------------------------------------------------

            except MLEngineError as exc:
                raise BatchRetryableError(
                    "Le moteur de prédiction "
                    "ou d'explication est "
                    "temporairement indisponible."
                ) from exc

            # ------------------------------------------------
            # PROBABILITÉ ET RISQUE
            # ------------------------------------------------

            probability = (
                prediction_result[
                    "churn_probability"
                ]
            )

            risk_level = (
                get_risk_level(
                    probability
                )
            )

            # ------------------------------------------------
            # SAUVEGARDE DE LA PRÉDICTION
            # ------------------------------------------------

            Prediction.objects.create(
                user=user,
                batch=batch,
                input_data=cleaned_data,
                explanation=explanation,
                prediction=(
                    prediction_result[
                        "prediction"
                    ]
                ),
                prediction_label=(
                    prediction_result[
                        "prediction_label"
                    ]
                ),
                churn_probability=(
                    probability
                ),
                risk_level=(
                    risk_level
                ),
                threshold=(
                    prediction_result[
                        "threshold"
                    ]
                ),
                model_name=(
                    prediction_result[
                        "model_name"
                    ]
                ),
                model_version=(
                    prediction_result[
                        "model_version"
                    ]
                ),
            )

            successful_rows += 1

            # ------------------------------------------------
            # CHURN / NO CHURN
            # ------------------------------------------------

            if (
                prediction_result[
                    "prediction"
                ]
                == Prediction
                .PREDICTION_CHURN
            ):
                churn_count += 1

            else:
                no_churn_count += 1

            # ------------------------------------------------
            # RISQUE
            # ------------------------------------------------

            if (
                risk_level
                == Prediction.RISK_LOW
            ):
                low_risk_count += 1

            elif (
                risk_level
                == Prediction
                .RISK_MEDIUM
            ):
                medium_risk_count += 1

            else:
                high_risk_count += 1

            # ------------------------------------------------
            # PROGRESSION + BATTEMENT DE CŒUR
            # ------------------------------------------------

            save_batch_progress(
                batch,
                successful_rows=(
                    successful_rows
                ),
                failed_rows=(
                    failed_rows
                ),
                churn_count=(
                    churn_count
                ),
                no_churn_count=(
                    no_churn_count
                ),
                low_risk_count=(
                    low_risk_count
                ),
                medium_risk_count=(
                    medium_risk_count
                ),
                high_risk_count=(
                    high_risk_count
                ),
                error_messages=(
                    error_messages
                ),
            )

        # ====================================================
        # FIN NORMALE DU TRAITEMENT
        # ====================================================

        batch.completed_at = (
            timezone.now()
        )

        batch.last_activity_at = (
            timezone.now()
        )

        if successful_rows:
            batch.status = (
                PredictionBatch
                .STATUS_COMPLETED
            )

        else:
            batch.status = (
                PredictionBatch
                .STATUS_FAILED
            )

        batch.save(
            update_fields=[
                "status",
                "completed_at",
                "last_activity_at",
            ]
        )

        return batch

    # ========================================================
    # ERREUR TEMPORAIRE CONNUE
    # ========================================================

    except BatchRetryableError as exc:
        mark_batch_pending_for_retry(
            batch,
            (
                "Une nouvelle tentative "
                "de traitement va être "
                "effectuée automatiquement. "
                f"Raison : {exc}"
            ),
        )

        raise

    # ========================================================
    # ERREUR PERMANENTE
    # ========================================================

    except BatchProcessingError as exc:
        mark_batch_failed(
            batch,
            str(exc),
        )

        raise

    # ========================================================
    # ERREUR TECHNIQUE INATTENDUE
    # ========================================================

    except Exception as exc:
        message = (
            "Une erreur technique temporaire "
            "est survenue pendant le "
            "traitement du fichier."
        )

        mark_batch_pending_for_retry(
            batch,
            (
                "Une nouvelle tentative "
                "de traitement va être "
                "effectuée automatiquement."
            ),
        )

        raise BatchRetryableError(
            message
        ) from exc


# ============================================================
# COMPATIBILITÉ AVEC L'ANCIEN FLUX
# ============================================================


def process_batch_csv(
    *,
    uploaded_file,
    user,
):
    """
    Fonction conservée pour maintenir
    la compatibilité avec certains tests
    ou usages synchrones.

    Le flux Web normal utilise désormais :

    prepare_batch_upload()
        ↓
    process_batch_task.delay(...)
        ↓
    Celery
        ↓
    process_batch()
    """

    batch = prepare_batch_upload(
        uploaded_file=uploaded_file,
        user=user,
    )

    return process_batch(
        batch_id=batch.pk,
    )