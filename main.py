# main.py
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import os, shutil, sqlite3, uuid, datetime

app = FastAPI(title="Voice Micro Communities MVP")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "data.db")
os.makedirs(UPLOAD_DIR, exist_ok=True)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS voices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        original_name TEXT,
        username TEXT,
        caption TEXT,
        created_at TEXT,
        likes INTEGER DEFAULT 0
    )
    """)
    conn.commit()
    conn.close()

init_db()

def save_file(upload_file: UploadFile) -> str:
    ext = os.path.splitext(upload_file.filename)[1] or ".mp3"
    unique_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = os.path.join(UPLOAD_DIR, unique_name)
    with open(dest_path, "wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    return unique_name

@app.post("/upload-voice/")
async def upload_voice(file: UploadFile = File(...), username: str = Form(...), caption: str = Form(None)):
    if not file:
        raise HTTPException(status_code=400, detail="File required")
    saved_name = save_file(file)
    created_at = datetime.datetime.utcnow().isoformat()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO voices (filename, original_name, username, caption, created_at) VALUES (?, ?, ?, ?, ?)",
              (saved_name, file.filename, username, caption, created_at))
    conn.commit()
    voice_id = c.lastrowid
    conn.close()
    return {"status":"ok", "id": voice_id, "file": saved_name, "created_at": created_at}

@app.get("/feed/")
def get_feed(limit: int = 50, offset: int = 0):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, filename, original_name, username, caption, created_at, likes FROM voices ORDER BY created_at DESC LIMIT ? OFFSET ?", (limit, offset))
    rows = c.fetchall()
    conn.close()
    feed = []
    for r in rows:
        feed.append({
            "id": r[0],
            "url": f"/voice/{r[0]}",
            "filename": r[1],
            "original_name": r[2],
            "username": r[3],
            "caption": r[4],
            "created_at": r[5],
            "likes": r[6]
        })
    return {"feed": feed}

@app.get("/voice/{voice_id}")
def get_voice(voice_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT filename FROM voices WHERE id = ?", (voice_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Not found")
    filepath = os.path.join(UPLOAD_DIR, row[0])
    return FileResponse(filepath, media_type="audio/mpeg", filename=row[0])

@app.post("/like/{voice_id}")
def like_voice(voice_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE voices SET likes = likes + 1 WHERE id = ?", (voice_id,))
    conn.commit()
    c.execute("SELECT likes FROM voices WHERE id = ?", (voice_id,))
    likes = c.fetchone()[0]
    conn.close()
    return {"id": voice_id, "likes": likes}

@app.get("/health")
def health():
    return {"status":"ok"}
