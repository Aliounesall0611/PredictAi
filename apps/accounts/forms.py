from django import forms
from django.contrib.auth import (
    authenticate,
    get_user_model,
)
from django.contrib.auth.forms import (
    PasswordChangeForm,
    ReadOnlyPasswordHashField,
)
from django.contrib.auth.hashers import (
    UNUSABLE_PASSWORD_PREFIX,
)
from django.contrib.auth.password_validation import (
    validate_password,
)
from django.core.exceptions import ValidationError


User = get_user_model()


# ============================================================
# FORMULAIRE DJANGO ADMIN - CRÉATION UTILISATEUR
# ============================================================


class CustomUserCreationForm(forms.ModelForm):
    """
    Formulaire utilisé par Django Admin
    pour créer un utilisateur.
    """

    password1 = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput,
    )

    password2 = forms.CharField(
        label="Confirmation du mot de passe",
        strip=False,
        widget=forms.PasswordInput,
    )

    class Meta:
        model = User

        fields = (
            "first_name",
            "last_name",
            "email",
            "role",
        )

    def clean_email(self):
        email = (
            self.cleaned_data["email"]
            .strip()
            .lower()
        )

        if User.objects.filter(
            email__iexact=email
        ).exists():
            raise forms.ValidationError(
                "Un utilisateur existe déjà avec "
                "cette adresse e-mail."
            )

        return email

    def clean_password2(self):
        password1 = self.cleaned_data.get(
            "password1"
        )

        password2 = self.cleaned_data.get(
            "password2"
        )

        if (
            password1
            and password2
            and password1 != password2
        ):
            raise forms.ValidationError(
                "Les deux mots de passe ne "
                "correspondent pas."
            )

        if password2:
            user = self.instance

            user.email = (
                self.cleaned_data.get(
                    "email",
                    "",
                )
            )

            try:
                validate_password(
                    password2,
                    user=user,
                )

            except ValidationError as exc:
                raise forms.ValidationError(
                    exc.messages
                ) from exc

        return password2

    def save(
        self,
        commit=True,
    ):
        user = super().save(
            commit=False
        )

        user.set_password(
            self.cleaned_data[
                "password1"
            ]
        )

        if commit:
            user.save()

        return user


# ============================================================
# FORMULAIRE DJANGO ADMIN - MODIFICATION UTILISATEUR
# ============================================================


class CustomUserChangeForm(forms.ModelForm):
    """
    Formulaire utilisé par Django Admin
    pour modifier un utilisateur existant.
    """

    password = ReadOnlyPasswordHashField(
        label="Mot de passe",
        help_text=(
            "Les mots de passe ne sont pas "
            "stockés en clair. Vous pouvez "
            "modifier le mot de passe depuis "
            "l'interface dédiée."
        ),
    )

    class Meta:
        model = User

        fields = (
            "first_name",
            "last_name",
            "email",
            "password",
            "role",
            "is_active",
            "is_staff",
            "is_superuser",
        )

    def clean_password(self):
        password = self.initial.get(
            "password"
        )

        if (
            password
            and password.startswith(
                UNUSABLE_PASSWORD_PREFIX
            )
        ):
            return password

        return password


# ============================================================
# FORMULAIRE D'INSCRIPTION PUBLIC
# ============================================================


class RegisterForm(forms.Form):
    """
    Formulaire utilisé sur /register/.
    """

    first_name = forms.CharField(
        label="Prénom",
        required=False,
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Votre prénom",
                "autocomplete": "given-name",
            }
        ),
    )

    last_name = forms.CharField(
        label="Nom",
        required=False,
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Votre nom",
                "autocomplete": "family-name",
            }
        ),
    )

    email = forms.EmailField(
        label="Adresse e-mail",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": (
                    "exemple@email.com"
                ),
                "autocomplete": "email",
            }
        ),
    )

    password1 = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": (
                    "Votre mot de passe"
                ),
                "autocomplete": (
                    "new-password"
                ),
            }
        ),
    )

    password2 = forms.CharField(
        label="Confirmer le mot de passe",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": (
                    "Confirmez le mot de passe"
                ),
                "autocomplete": (
                    "new-password"
                ),
            }
        ),
    )

    def clean_first_name(self):
        return (
            self.cleaned_data[
                "first_name"
            ].strip()
        )

    def clean_last_name(self):
        return (
            self.cleaned_data[
                "last_name"
            ].strip()
        )

    def clean_email(self):
        email = (
            self.cleaned_data["email"]
            .strip()
            .lower()
        )

        if User.objects.filter(
            email__iexact=email
        ).exists():
            raise forms.ValidationError(
                "Un compte existe déjà avec "
                "cette adresse e-mail."
            )

        return email

    def clean(self):
        cleaned_data = super().clean()

        email = cleaned_data.get(
            "email"
        )

        password1 = cleaned_data.get(
            "password1"
        )

        password2 = cleaned_data.get(
            "password2"
        )

        if (
            password1
            and password2
            and password1 != password2
        ):
            self.add_error(
                "password2",
                (
                    "Les deux mots de passe "
                    "ne correspondent pas."
                ),
            )

        if password1:
            user = User(
                email=email or ""
            )

            try:
                validate_password(
                    password1,
                    user=user,
                )

            except ValidationError as exc:
                self.add_error(
                    "password1",
                    exc,
                )

        return cleaned_data

    def save(self):
        """
        Crée réellement l'utilisateur.
        """

        return User.objects.create_user(
            email=self.cleaned_data[
                "email"
            ],
            password=self.cleaned_data[
                "password1"
            ],
            first_name=self.cleaned_data[
                "first_name"
            ],
            last_name=self.cleaned_data[
                "last_name"
            ],
        )


# ============================================================
# FORMULAIRE DE CONNEXION
# ============================================================


class LoginForm(forms.Form):
    """
    Formulaire utilisé sur /login/.
    """

    email = forms.EmailField(
        label="Adresse e-mail",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": (
                    "exemple@email.com"
                ),
                "autocomplete": "email",
            }
        ),
    )

    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": (
                    "Votre mot de passe"
                ),
                "autocomplete": (
                    "current-password"
                ),
            }
        ),
    )

    def __init__(
        self,
        request=None,
        *args,
        **kwargs,
    ):
        super().__init__(
            *args,
            **kwargs,
        )

        self.request = request
        self.user = None

    def clean(self):
        cleaned_data = super().clean()

        email = cleaned_data.get(
            "email"
        )

        password = cleaned_data.get(
            "password"
        )

        if email and password:
            self.user = authenticate(
                request=self.request,
                username=email,
                password=password,
            )

            if self.user is None:
                raise forms.ValidationError(
                    "Adresse e-mail ou mot "
                    "de passe incorrect."
                )

            if not self.user.is_active:
                raise forms.ValidationError(
                    "Ce compte est désactivé."
                )

        return cleaned_data

    def get_user(self):
        return self.user


# ============================================================
# FORMULAIRE PROFIL
# ============================================================


class ProfileUpdateForm(forms.ModelForm):
    """
    Permet à l'utilisateur connecté
    de modifier uniquement ses propres
    informations personnelles.

    Le rôle n'est volontairement pas éditable.
    """

    class Meta:
        model = User

        fields = (
            "first_name",
            "last_name",
            "email",
        )

        labels = {
            "first_name": "Prénom",
            "last_name": "Nom",
            "email": "Adresse e-mail",
        }

        widgets = {
            "first_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Votre prénom",
                    "autocomplete": "given-name",
                }
            ),
            "last_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Votre nom",
                    "autocomplete": "family-name",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                    "placeholder": (
                        "exemple@email.com"
                    ),
                    "autocomplete": "email",
                }
            ),
        }

    def clean_first_name(self):
        return (
            self.cleaned_data[
                "first_name"
            ].strip()
        )

    def clean_last_name(self):
        return (
            self.cleaned_data[
                "last_name"
            ].strip()
        )

    def clean_email(self):
        email = (
            self.cleaned_data["email"]
            .strip()
            .lower()
        )

        duplicate = (
            User.objects.filter(
                email__iexact=email
            )
            .exclude(
                pk=self.instance.pk
            )
            .exists()
        )

        if duplicate:
            raise forms.ValidationError(
                "Un autre compte utilise déjà "
                "cette adresse e-mail."
            )

        return email


# ============================================================
# CHANGEMENT DE MOT DE PASSE
# ============================================================


class AccountPasswordChangeForm(
    PasswordChangeForm
):
    """
    Version personnalisée du formulaire
    Django de changement de mot de passe.
    """

    def __init__(
        self,
        user,
        *args,
        **kwargs,
    ):
        super().__init__(
            user,
            *args,
            **kwargs,
        )

        self.fields[
            "old_password"
        ].label = (
            "Mot de passe actuel"
        )

        self.fields[
            "new_password1"
        ].label = (
            "Nouveau mot de passe"
        )

        self.fields[
            "new_password2"
        ].label = (
            "Confirmer le nouveau mot de passe"
        )

        self.fields[
            "old_password"
        ].widget.attrs.update(
            {
                "class": "form-control",
                "autocomplete": (
                    "current-password"
                ),
                "placeholder": (
                    "Votre mot de passe actuel"
                ),
            }
        )

        self.fields[
            "new_password1"
        ].widget.attrs.update(
            {
                "class": "form-control",
                "autocomplete": (
                    "new-password"
                ),
                "placeholder": (
                    "Nouveau mot de passe"
                ),
            }
        )

        self.fields[
            "new_password2"
        ].widget.attrs.update(
            {
                "class": "form-control",
                "autocomplete": (
                    "new-password"
                ),
                "placeholder": (
                    "Confirmez le mot de passe"
                ),
            }
        )