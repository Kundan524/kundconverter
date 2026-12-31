from pathlib import Path
from tempfile import NamedTemporaryFile
import gzip
import json
import os
import re

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

app = FastAPI(title="KUND Converter", version="0.1.0")

# Initial prototype limit for safe testing. This is a server setting,
# not a permanent product quota; adjust after choosing hosting/resources.
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))

def safe_stem(filename: str) -> str:
    stem = Path(filename).stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-")
    return (stem or "converted")[:100]

def validate_bhumap(raw: bytes) -> None:
    try:
        decoded = gzip.decompress(raw)
        data = json.loads(decoded.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="यह फाइल पढ़ने योग्य GZIP/JSON BHUMAP संरचना में नहीं है."
        ) from exc

    required = {
        "format", "version", "coordinate_system", "linework",
        "texts", "regions"
    }
    if not isinstance(data, dict) or not required.issubset(data.keys()):
        raise HTTPException(
            status_code=422,
            detail="BHUMAP की आवश्यक संरचना नहीं मिली; फाइल को सुरक्षित रखने के लिए conversion रोक दिया गया."
        )
    if data.get("format") != "bhu_meter_cad_package":
        raise HTTPException(
            status_code=422,
            detail="यह BHUMAP format इस prototype में पहचाना नहीं गया."
        )

@app.get("/")
def home():
    return {
        "name": "KUND Converter",
        "status": "prototype",
        "message": "Conversion API is running."
    }

@app.post("/convert")
async def convert(file: UploadFile = File(...)):
    filename = file.filename or "upload"
    suffix = Path(filename).suffix.lower()

    if suffix not in {".bhumap", ".pdf"}:
        raise HTTPException(status_code=415, detail="केवल PDF और .bhumap फाइल स्वीकार हैं.")

    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="यह prototype upload limit से बड़ी फाइल है. Hosting तय होने पर limit बढ़ाई जा सकती है."
        )

    if suffix == ".pdf":
        raise HTTPException(
            status_code=501,
            detail="PDF conversion engine अभी तैयार नहीं है. अधूरी conversion देने के बजाय इसे रोका गया है."
        )

    validate_bhumap(raw)

    output_name = safe_stem(filename) + ".kund"
    temp = NamedTemporaryFile(prefix="kund_", suffix=".kund", delete=False)
    temp_path = Path(temp.name)
    try:
        # Critical requirement: write the original bytes unchanged.
        temp.write(raw)
        temp.close()
        if temp_path.read_bytes() != raw:
            raise HTTPException(status_code=500, detail="Byte verification असफल; download रोका गया.")
    except Exception:
        temp.close()
        temp_path.unlink(missing_ok=True)
        raise

    return FileResponse(
        path=temp_path,
        media_type="application/octet-stream",
        filename=output_name,
        background=BackgroundTask(lambda: temp_path.unlink(missing_ok=True))
    )
