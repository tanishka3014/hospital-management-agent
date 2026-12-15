import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.appointments.routes.api import router

app = FastAPI(title="Appointment Module")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "FRONTEND_ORIGIN",
        "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def home():
    return {"message": "Appointment API is running!"}