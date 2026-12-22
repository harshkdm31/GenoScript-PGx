from fastapi import APIRouter

from api.schemas import PredictionStatus
from src.models.registry import get_model_status

router = APIRouter(prefix="/prediction", tags=["prediction"])


@router.get("/status", response_model=PredictionStatus)
def prediction_status():
    return get_model_status()
