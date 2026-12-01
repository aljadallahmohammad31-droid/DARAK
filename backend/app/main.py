from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

app = FastAPI()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
SITE_DIR = os.path.join(ROOT_DIR, "site")

# ربط مجلد site بالكامل ليتمكن المتصفح من جلب البيانات والملفات
app.mount("/site", StaticFiles(directory=SITE_DIR), name="site")

@app.get("/")
async def read_index():
    return FileResponse(os.path.join(SITE_DIR, "index.html"))
