from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import chat, conversations, memory, proof_of_work

app = FastAPI(title="NeuraDesk Backend - Phase 1")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://localhost:5173",
        "http://127.0.0.1:8080",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/api/v1", tags=["chat"])
app.include_router(conversations.router, prefix="/api/v1/conversations", tags=["conversations"])
app.include_router(memory.router, prefix="/api/v1/memory", tags=["memory"])
app.include_router(proof_of_work.router, prefix="/api/v1/proof-of-work", tags=["proof-of-work"])


@app.get("/api/v1/health")
def health():
    return {"message": "NeuraDesk Backend Running!"}
