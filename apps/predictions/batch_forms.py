from pathlib import Path

from django import forms


MAX_CSV_SIZE = 2 * 1024 * 1024  # 2 Mo


class BatchPredictionForm(forms.Form):
    """
    Formulaire d'import d'un fichier CSV
    pour effectuer plusieurs prédictions.
    """

    csv_file = forms.FileField(
        label="Fichier CSV",
        help_text=(
            "Format CSV uniquement. "
            "Taille maximale : 2 Mo."
        ),
        widget=forms.ClearableFileInput(
            attrs={
                "class": "form-control",
                "accept": ".csv,text/csv",
            }
        ),
    )

    def clean_csv_file(self):
        uploaded_file = self.cleaned_data[
            "csv_file"
        ]

        extension = Path(
            uploaded_file.name
        ).suffix.lower()

        if extension != ".csv":
            raise forms.ValidationError(
                "Le fichier doit être au format CSV."
            )

        if uploaded_file.size > MAX_CSV_SIZE:
            raise forms.ValidationError(
                "Le fichier dépasse la taille "
                "maximale autorisée de 2 Mo."
            )

        return uploaded_file