"""Turn an uploaded Apple Health export into run documents, without touching data/raw.

The conversion and parsing come from the pipeline scripts, so an upload produces the same run
documents as converting the export to FIT and running load_runs.py. Everything is written to a
temporary folder that is removed when the import finishes.
"""

import sys
import tempfile
import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent.parent
# Vercel's build copies pipeline/ into the backend folder (see vercel.json). Locally it sits at the repo root.
PIPELINE = BACKEND / "pipeline" if (BACKEND / "pipeline").exists() else BACKEND.parent.parent / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))


class NoRunningWorkouts(ValueError):
    """The export has no running workouts to import."""


def _extract_zip(archive_path, export_dir):
    """Copy export.xml and workout-routes/*.gpx out of the zip, whatever folder they sit in."""
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            name = member.filename
            if name.endswith("/export.xml") or name == "export.xml":
                target = export_dir / "export.xml"
            elif "workout-routes/" in name and name.lower().endswith(".gpx"):
                target = export_dir / "workout-routes" / Path(name).name
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, open(target, "wb") as destination:
                while chunk := source.read(1024 * 1024):
                    destination.write(chunk)


def import_export(upload_path, original_name):
    """Return run documents (same shape as load_runs.parse_run) for a .xml or .zip export."""
    # Imported here so a missing pipeline only breaks uploads, not the whole API
    import convert_apple_health
    import load_runs

    with tempfile.TemporaryDirectory() as work:
        work_dir = Path(work)
        export_dir = work_dir / "export"
        export_dir.mkdir()
        if original_name.lower().endswith(".zip"):
            _extract_zip(upload_path, export_dir)
        else:
            (export_dir / "export.xml").write_bytes(Path(upload_path).read_bytes())

        if not (export_dir / "export.xml").exists():
            raise ValueError("No export.xml found. Upload the export.zip from the Health app, or its export.xml.")

        fit_dir = work_dir / "fit"
        written = convert_apple_health.convert_export(export_dir, fit_dir, overwrite=True)
        if not written:
            raise NoRunningWorkouts("No running workouts were found in this export.")
        return [load_runs.parse_run(path) for path in written]
