from fastapi import APIRouter, HTTPException, Query

from api.schemas import InterpretationRequest, InterpretationResponse
from src.recommendation.engine import interpret_request
from src.rag.retriever import retrieve_evidence

router = APIRouter(prefix="/pharmacogenomics", tags=["pharmacogenomics"])


@router.post("/interpret", response_model=InterpretationResponse)
def interpret(request: InterpretationRequest):
    return interpret_request(
        request.gene, request.drug, genotype=request.genotype, phenotype=request.phenotype
    )


@router.get("/evidence")
def evidence(gene: str = Query(min_length=1, max_length=32), drug: str = Query(min_length=1, max_length=200)):
    if not gene.strip() or not drug.strip():
        raise HTTPException(status_code=422, detail="gene and drug must not be blank")
    return retrieve_evidence(gene, drug)
