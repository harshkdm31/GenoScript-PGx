from fastapi import APIRouter, HTTPException, Query

from src.drugs.drug_data import lookup_drug, search_drugs

router = APIRouter(prefix="/drugs", tags=["drugs"])


@router.get("/search")
def search(query: str = Query(min_length=1, max_length=120), limit: int = Query(default=25, ge=1, le=100)):
    results = search_drugs(query, limit=limit)
    return {"results": results, "count": len(results)}


@router.get("/{identifier}")
def get_drug(identifier: str):
    record = lookup_drug(identifier)
    if record is None:
        raise HTTPException(status_code=404, detail="No exact ClinPGx chemical ID or name was found.")
    return record
