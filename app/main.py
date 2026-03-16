from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.admin_router import router as admin_router


app = FastAPI(
    title="Admin Dashboard API",
    description="Internal admin tool for Headstart CRM Onboarding",
    version="1.0.0",
)

origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:5175",
    "http://localhost:3000",
    "http://localhost:8000",
    "http://localhost:8080",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
    "http://127.0.0.1:5175",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:8000",
    "http://127.0.0.1:8080",
    "https://localhost:5173",
    "https://localhost:5174",
    "https://localhost:5175",
    "https://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ──────────────────────────────────────────────
app.include_router(admin_router)


# ─── Health Check ─────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "ok", "message": "Admin Dashboard API is running"}
