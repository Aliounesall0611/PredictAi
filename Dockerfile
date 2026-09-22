# ---------------------------------------------------------
# ÉTAPE 1 : BASE PYTHON
# ---------------------------------------------------------

FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app


# ---------------------------------------------------------
# DÉPENDANCES SYSTÈME
# ---------------------------------------------------------

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*


# ---------------------------------------------------------
# DÉPENDANCES PYTHON
# ---------------------------------------------------------

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt


# ---------------------------------------------------------
# APPLICATION
# ---------------------------------------------------------

COPY . .


# ---------------------------------------------------------
# PORT DJANGO
# ---------------------------------------------------------

EXPOSE 8000


# ---------------------------------------------------------
# COMMANDE PAR DÉFAUT
# ---------------------------------------------------------

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]