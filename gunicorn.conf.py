import os
from pathlib import Path

from prometheus_client import (
    multiprocess,
)


# ============================================================
# GUNICORN
# ============================================================


bind = (
    "0.0.0.0:8000"
)


workers = int(
    os.environ.get(
        "GUNICORN_WORKERS",
        "3",
    )
)


threads = int(
    os.environ.get(
        "GUNICORN_THREADS",
        "2",
    )
)


timeout = int(
    os.environ.get(
        "GUNICORN_TIMEOUT",
        "120",
    )
)


accesslog = "-"


errorlog = "-"


capture_output = True


worker_tmp_dir = (
    "/dev/shm"
)


# ============================================================
# PROMETHEUS MULTIPROCESS
# ============================================================


def on_starting(
    server,
):
    directory = (
        os.environ.get(
            "PROMETHEUS_MULTIPROC_DIR"
        )
    )

    if not directory:
        return

    path = Path(
        directory
    )

    path.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Fichiers provenant d'une ancienne
    # exécution Gunicorn.
    for file_path in path.glob(
        "*.db"
    ):
        try:
            file_path.unlink()

        except OSError:
            pass


def child_exit(
    server,
    worker,
):
    """
    Nettoyage des métriques associées
    à un worker Gunicorn terminé.
    """

    if os.environ.get(
        "PROMETHEUS_MULTIPROC_DIR"
    ):
        multiprocess.mark_process_dead(
            worker.pid
        )