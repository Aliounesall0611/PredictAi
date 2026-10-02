from django import forms


YES_NO_CHOICES = [
    ("Yes", "Oui"),
    ("No", "Non"),
]

GENDER_CHOICES = [
    ("Female", "Femme"),
    ("Male", "Homme"),
]

SENIOR_CITIZEN_CHOICES = [
    ("No", "Non"),
    ("Yes", "Oui"),
]

MULTIPLE_LINES_CHOICES = [
    ("No", "Non"),
    ("Yes", "Oui"),
    (
        "No phone service",
        "Aucun service téléphonique",
    ),
]

INTERNET_SERVICE_CHOICES = [
    ("DSL", "DSL"),
    ("Fiber optic", "Fibre optique"),
    ("No", "Aucun"),
]

INTERNET_OPTION_CHOICES = [
    ("No", "Non"),
    ("Yes", "Oui"),
    (
        "No internet service",
        "Aucun service Internet",
    ),
]

CONTRACT_CHOICES = [
    (
        "Month-to-month",
        "Mensuel",
    ),
    (
        "One year",
        "Un an",
    ),
    (
        "Two year",
        "Deux ans",
    ),
]

PAYMENT_METHOD_CHOICES = [
    (
        "Electronic check",
        "Chèque électronique",
    ),
    (
        "Mailed check",
        "Chèque envoyé par courrier",
    ),
    (
        "Bank transfer (automatic)",
        "Virement bancaire automatique",
    ),
    (
        "Credit card (automatic)",
        "Carte bancaire automatique",
    ),
]


class ChurnPredictionForm(forms.Form):
    gender = forms.ChoiceField(
        label="Genre",
        choices=GENDER_CHOICES,
    )

    SeniorCitizen = forms.ChoiceField(
        label="Client senior",
        choices=SENIOR_CITIZEN_CHOICES,
    )

    Partner = forms.ChoiceField(
        label="Partenaire ou conjoint",
        choices=YES_NO_CHOICES,
    )

    Dependents = forms.ChoiceField(
        label="Personnes à charge",
        choices=YES_NO_CHOICES,
    )

    tenure = forms.IntegerField(
        label="Ancienneté (mois)",
        min_value=0,
        max_value=72,
        widget=forms.NumberInput(
            attrs={
                "placeholder": "Ex. 24",
            }
        ),
    )

    PhoneService = forms.ChoiceField(
        label="Service téléphonique",
        choices=YES_NO_CHOICES,
    )

    MultipleLines = forms.ChoiceField(
        label="Plusieurs lignes",
        choices=MULTIPLE_LINES_CHOICES,
    )

    InternetService = forms.ChoiceField(
        label="Service Internet",
        choices=INTERNET_SERVICE_CHOICES,
    )

    OnlineSecurity = forms.ChoiceField(
        label="Sécurité en ligne",
        choices=INTERNET_OPTION_CHOICES,
    )

    OnlineBackup = forms.ChoiceField(
        label="Sauvegarde en ligne",
        choices=INTERNET_OPTION_CHOICES,
    )

    DeviceProtection = forms.ChoiceField(
        label="Protection des appareils",
        choices=INTERNET_OPTION_CHOICES,
    )

    TechSupport = forms.ChoiceField(
        label="Assistance technique",
        choices=INTERNET_OPTION_CHOICES,
    )

    StreamingTV = forms.ChoiceField(
        label="Streaming TV",
        choices=INTERNET_OPTION_CHOICES,
    )

    StreamingMovies = forms.ChoiceField(
        label="Streaming de films",
        choices=INTERNET_OPTION_CHOICES,
    )

    Contract = forms.ChoiceField(
        label="Type de contrat",
        choices=CONTRACT_CHOICES,
    )

    PaperlessBilling = forms.ChoiceField(
        label="Facturation électronique",
        choices=YES_NO_CHOICES,
    )

    PaymentMethod = forms.ChoiceField(
        label="Mode de paiement",
        choices=PAYMENT_METHOD_CHOICES,
    )

    MonthlyCharges = forms.DecimalField(
        label="Frais mensuels",
        min_value=0,
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "step": "0.01",
                "placeholder": "Ex. 89.50",
            }
        ),
    )

    TotalCharges = forms.DecimalField(
        label="Montant total facturé",
        min_value=0,
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "step": "0.01",
                "placeholder": "Ex. 1074.00",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(
            *args,
            **kwargs,
        )

        for field in self.fields.values():
            if isinstance(
                field.widget,
                forms.Select,
            ):
                field.widget.attrs.update(
                    {
                        "class": "form-select",
                    }
                )
            else:
                field.widget.attrs.update(
                    {
                        "class": "form-control",
                    }
                )

    def clean(self):
        cleaned_data = super().clean()

        phone_service = cleaned_data.get(
            "PhoneService"
        )

        multiple_lines = cleaned_data.get(
            "MultipleLines"
        )

        internet_service = cleaned_data.get(
            "InternetService"
        )

        internet_fields = [
            "OnlineSecurity",
            "OnlineBackup",
            "DeviceProtection",
            "TechSupport",
            "StreamingTV",
            "StreamingMovies",
        ]

        if (
            phone_service == "No"
            and multiple_lines
            != "No phone service"
        ):
            self.add_error(
                "MultipleLines",
                (
                    "Lorsque le client n'a pas de "
                    "service téléphonique, choisissez "
                    "« Aucun service téléphonique »."
                ),
            )

        if (
            phone_service == "Yes"
            and multiple_lines
            == "No phone service"
        ):
            self.add_error(
                "MultipleLines",
                (
                    "Ce client possède un service "
                    "téléphonique. Choisissez "
                    "« Oui » ou « Non »."
                ),
            )

        if internet_service == "No":
            for field_name in internet_fields:
                value = cleaned_data.get(
                    field_name
                )

                if (
                    value
                    and value
                    != "No internet service"
                ):
                    self.add_error(
                        field_name,
                        (
                            "Lorsque le client n'a pas "
                            "de service Internet, "
                            "choisissez « Aucun service "
                            "Internet »."
                        ),
                    )

        elif internet_service in {
            "DSL",
            "Fiber optic",
        }:
            for field_name in internet_fields:
                if (
                    cleaned_data.get(
                        field_name
                    )
                    == "No internet service"
                ):
                    self.add_error(
                        field_name,
                        (
                            "Ce client possède un "
                            "service Internet. "
                            "Choisissez « Oui » "
                            "ou « Non »."
                        ),
                    )

        return cleaned_data