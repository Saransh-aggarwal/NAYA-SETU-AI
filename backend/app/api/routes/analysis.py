"""Document analysis and user-confirmed correction routes."""

from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from ...documents import TYPES, extract, review
from ...retrieval_data import GUIDES
from ...services.storage import StorageBackend


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    original_id: str
    text: str = Field(min_length=1, max_length=50000)
    confirm: Literal[True]
    format: Literal["pdf", "docx"] = "docx"
    type_id: str | None = Field(default=None, max_length=40)


def build_router(
    upload_limit: int,
    storage: StorageBackend,
    owner_dep,
) -> APIRouter:
    router = APIRouter()

    @router.post("/analysis")
    def analysis(file: UploadFile, owner: owner_dep, type_id: str):
        if type_id not in TYPES:
            raise HTTPException(422, "Unsupported document type.")
        raw = file.file.read(upload_limit + 1)
        if len(raw) > upload_limit:
            raise HTTPException(413, "File too large.")
        text = extract(file.filename or "", raw)
        original_id = storage.save_upload(owner, type_id, raw)
        return {
            "original_id": original_id,
            "source": GUIDES[type_id],
            **review(text, type_id=type_id),
        }

    @router.post("/corrections")
    def correct(body: Correction, owner: owner_dep):
        storage.verify_upload(owner, body.original_id, type_id=body.type_id)
        return storage.save_output(owner, "corrected", body.text, body.format)

    return router
