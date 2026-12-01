from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

app = FastAPI()

# مسار مجلد app الحالي
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# بما أن الهيكلية تبين أن backend و site في الجذر، نصعد خطوة إلى الوراء لنصل لجذر المشروع ثم ندخل إلى site
ROOT_DIR = os.path.dirname(BASE_DIR)
SITE_DIR = os.path.join(os.path.dirname(ROOT_DIR), "site")

# كاحتياط، إذا كان site بجانب backend مباشرة في نفس الجذر الرئيسي:
if not os.path.exists(SITE_DIR):
    SITE_DIR = os.path.join(os.path.dirname(BASE_DIR), "site")

# ربط ملفات الواجهة الثابتة
if os.path.exists(SITE_DIR):
    app.mount("/static", StaticFiles(directory=SITE_DIR), name="static")

@app.get("/")
async def read_index():
    index_path = os.path.join(SITE_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"detail": "Frontend site directory not found."}
