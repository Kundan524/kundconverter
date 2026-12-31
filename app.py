from pathlib import Path
from tempfile import NamedTemporaryFile
import gzip, json, os, re
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from starlette.background import BackgroundTask

app = FastAPI(title="KUND Converter", version="0.2.0",
              docs_url=None, redoc_url=None, openapi_url=None)
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))

PAGE = """<!doctype html><html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>KUND Converter</title><style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:#f4f6fa;font-family:Arial,sans-serif;color:#172033;display:grid;place-items:center;padding:20px}
main{width:100%;max-width:460px;background:white;border:1px solid #e4e8f0;border-radius:20px;padding:30px 24px;text-align:center;box-shadow:0 10px 35px #17203312}
h1{margin:0 0 8px;font-size:30px}p{color:#647089;line-height:1.5}input{display:none}
label{display:block;margin:26px 0 12px;padding:22px;border:2px dashed #b9c5d8;border-radius:14px;cursor:pointer;font-weight:bold;color:#24406e}
button,.download{display:block;width:100%;border:0;border-radius:11px;background:#2459d3;color:white;padding:14px;font-size:16px;font-weight:bold;cursor:pointer;text-decoration:none;margin-top:14px}
button:disabled{opacity:.6}.download{background:#16834a;display:none}.status{margin-top:18px;min-height:24px;font-size:14px}.hint,.foot{font-size:12px;color:#8993a5}
</style></head><body><main><h1>KUND Converter</h1>
<p>अपनी PDF या BHUMAP फाइल को KUND में बदलें।</p>
<form id="form"><label for="file">📁 अपनी फाइल चुनें</label>
<input id="file" type="file" accept=".pdf,.bhumap" required>
<p class="hint" id="filename">केवल PDF और .bhumap फाइल</p>
<button id="submit">Upload और Convert</button></form>
<div class="status" id="status"></div><a class="download" id="download">Download KUND</a>
<p class="foot">KUND Converter</p></main><script>
const form=document.getElementById('form'),file=document.getElementById('file');
const statusBox=document.getElementById('status'),btn=document.getElementById('submit'),dl=document.getElementById('download');
let url=null;
file.onchange=()=>{document.getElementById('filename').textContent=file.files[0]?.name||'केवल PDF और .bhumap फाइल';statusBox.textContent='';dl.style.display='none';if(url)URL.revokeObjectURL(url)};
form.onsubmit=async e=>{e.preventDefault();const f=file.files[0];if(!f)return;
const ext=f.name.toLowerCase().split('.').pop();if(!['pdf','bhumap'].includes(ext)){statusBox.textContent='केवल PDF और .bhumap फाइल चुनें।';return}
btn.disabled=true;btn.textContent='कृपया प्रतीक्षा करें...';statusBox.textContent='Conversion चल रहा है...';dl.style.display='none';
try{const fd=new FormData();fd.append('file',f);const r=await fetch('/convert',{method:'POST',body:fd});
if(!r.ok){let m='Conversion नहीं हो पाया।';try{m=(await r.json()).detail||m}catch{}throw Error(m)}
url=URL.createObjectURL(await r.blob());dl.href=url;dl.download=f.name.replace(/\\.[^.]+$/,'')+'.kund';dl.style.display='block';statusBox.textContent='Conversion पूरा हुआ। KUND फाइल डाउनलोड करें।'
}catch(err){statusBox.textContent=err.message}finally{btn.disabled=false;btn.textContent='Upload और Convert'}
};
</script></body></html>"""

def safe_stem(filename):
    stem = Path(filename).stem
    return (re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "converted")[:100]

def validate_bhumap(raw):
    try:
        data = json.loads(gzip.decompress(raw).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(422, "यह फाइल पढ़ने योग्य GZIP/JSON BHUMAP संरचना में नहीं है।") from exc
    required = {"format","version","coordinate_system","linework","texts","regions"}
    if not isinstance(data, dict) or not required.issubset(data):
        raise HTTPException(422, "BHUMAP की आवश्यक संरचना नहीं मिली; conversion रोक दिया गया।")
    if data.get("format") != "bhu_meter_cad_package":
        raise HTTPException(422, "यह BHUMAP format इस prototype में पहचाना नहीं गया।")

@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE

@app.post("/convert")
async def convert(file: UploadFile = File(...)):
    name = file.filename or "upload"
    suffix = Path(name).suffix.lower()
    if suffix not in {".bhumap",".pdf"}:
        raise HTTPException(415, "केवल PDF और .bhumap फाइल स्वीकार हैं।")
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "यह prototype upload limit से बड़ी फाइल है।")
    if suffix == ".pdf":
        raise HTTPException(501, "PDF conversion engine अभी तैयार नहीं है।")
    validate_bhumap(raw)
    tmp = NamedTemporaryFile(prefix="kund_", suffix=".kund", delete=False)
    path = Path(tmp.name)
    try:
        tmp.write(raw); tmp.close()
        if path.read_bytes() != raw:
            raise HTTPException(500, "Byte verification असफल; download रोका गया।")
    except Exception:
        tmp.close(); path.unlink(missing_ok=True); raise
    return FileResponse(path, media_type="application/octet-stream",
        filename=safe_stem(name)+".kund",
        background=BackgroundTask(lambda: path.unlink(missing_ok=True)))
