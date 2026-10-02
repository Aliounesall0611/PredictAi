class MLEngineError(Exception):
    """Exception de base du moteur ML PredictAI."""


class ModelNotFoundError(MLEngineError):
    """Le fichier du modèle n'a pas été trouvé."""


class InvalidPredictionInputError(MLEngineError):
    """Les données fournies au moteur sont invalides."""