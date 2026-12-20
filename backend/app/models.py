from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class OptimizeRequest(BaseModel):
    url: str


class JobResponse(BaseModel):
    job_id: str


class ProgressEvent(BaseModel):
    type: str          # "progress" | "result" | "error"
    step: Optional[str] = None
    message: Optional[str] = None
    data: Optional[Dict[str, Any]] = None


class OptimizeResult(BaseModel):
    item_id: Optional[str]
    original_title: str
    optimized_title: str
    optimized_description: str
    score_before: Dict[str, Any]
    score_after: Dict[str, Any]
    item_specs: Dict[str, Any]
    matched_category: str
    category_corrected: bool
    missing_spec_keys: List[str]
