import shutil
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel

from app.db import imported_runs_collection, settings_collection
from app.services.apple_import import import_export
from app.services.viewer import ensure_viewer, viewer_from

router = APIRouter(prefix="/imports", tags=["imports"])


class SourceChoice(BaseModel):
    source: Literal["runs", "imported"]


def _source_key(viewer):
    return f"runs_source:{viewer}"


@router.post("/apple-health")
def upload_apple_health(request: Request, response: Response, file: UploadFile = File(...)):
    """Replace this browser's imported runs with the running workouts in an Apple Health export."""
    name = file.filename or "export"
    if not name.lower().endswith((".zip", ".xml")):
        raise HTTPException(status_code=422, detail="Upload the export.zip from the Health app, or export.xml.")

    with tempfile.TemporaryDirectory() as folder:
        upload_path = Path(folder) / "upload"
        with open(upload_path, "wb") as destination:
            shutil.copyfileobj(file.file, destination)
        try:
            docs = import_export(upload_path, name)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    viewer = ensure_viewer(request, response)
    # Each upload replaces this browser's previous import. Nobody else's import is touched.
    collection = imported_runs_collection(viewer)
    collection.delete_many({})
    collection.insert_many(docs)
    # The upload shows the user's data right away. Other visitors still see the demo data.
    settings_collection.update_one({"_id": _source_key(viewer)}, {"$set": {"value": "imported"}}, upsert=True)
    return {"imported": len(docs), "source": "imported"}


@router.get("/source")
def get_source(request: Request):
    """Which data this browser sees, and how many runs its import holds."""
    viewer = viewer_from(request)
    if viewer is None:
        return {"source": "runs", "importedCount": 0}
    setting = settings_collection.find_one({"_id": _source_key(viewer)})
    source = setting.get("value", "runs") if setting else "runs"
    return {"source": source, "importedCount": imported_runs_collection(viewer).count_documents({})}


@router.post("/source")
def set_source(request: Request, response: Response, choice: SourceChoice):
    """Switch this browser between the demo data and its own import."""
    viewer = viewer_from(request)
    if choice.source == "imported":
        if viewer is None or imported_runs_collection(viewer).count_documents({}) == 0:
            raise HTTPException(status_code=409, detail="Upload an Apple Health export first.")
    elif viewer is None:
        return {"source": "runs"}  # this browser never uploaded, so there is nothing to switch
    settings_collection.update_one({"_id": _source_key(viewer)}, {"$set": {"value": choice.source}}, upsert=True)
    return {"source": choice.source}
