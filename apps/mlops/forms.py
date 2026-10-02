from pathlib import Path

from django import forms
from django.conf import settings

from .models import RetrainingJob


class RetrainingJobForm(
    forms.ModelForm
):
    """
    Formulaire administrateur pour lancer
    un réentraînement.
    """

    class Meta:
        model = RetrainingJob

        fields = [
            "dataset",
            "target_column",
        ]

        widgets = {
            "dataset": (
                forms.ClearableFileInput(
                    attrs={
                        "class": (
                            "form-control"
                        ),
                        "accept": ".csv",
                    }
                )
            ),

            "target_column": (
                forms.TextInput(
                    attrs={
                        "class": (
                            "form-control"
                        ),
                        "placeholder": (
                            "Churn"
                        ),
                    }
                )
            ),
        }

    def clean_dataset(
        self,
    ):
        uploaded_file = (
            self.cleaned_data[
                "dataset"
            ]
        )

        filename = (
            Path(
                uploaded_file.name
            ).name
        )

        if (
            not filename
            .lower()
            .endswith(
                ".csv"
            )
        ):
            raise forms.ValidationError(
                (
                    "Le dataset doit être "
                    "un fichier CSV."
                )
            )

        max_mb = getattr(
            settings,
            (
                "PREDICTAI_RETRAIN_"
                "MAX_UPLOAD_MB"
            ),
            25,
        )

        max_bytes = (
            int(
                max_mb
            )
            * 1024
            * 1024
        )

        if (
            uploaded_file.size
            > max_bytes
        ):
            raise forms.ValidationError(
                (
                    "Le dataset dépasse "
                    f"la limite de {max_mb} Mo."
                )
            )

        return uploaded_file

    def clean_target_column(
        self,
    ):
        target = str(
            self.cleaned_data[
                "target_column"
            ]
            or ""
        ).strip()

        if not target:
            return "Churn"

        if len(
            target
        ) > 100:
            raise forms.ValidationError(
                "Nom de colonne invalide."
            )

        return target