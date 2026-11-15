"""Training is intentionally unavailable without participant-level labels."""


class TrainingUnavailableError(RuntimeError):
    """Raised instead of manufacturing a label or a model metric."""


def train_model(*args, **kwargs):
    raise TrainingUnavailableError(
        "ClinPGx reference annotations are not patient-level response labels; no model was trained."
    )
