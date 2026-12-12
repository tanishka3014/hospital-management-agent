
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes.doctors import router as doctors_router

app = FastAPI(
    title="Hospital Management API",
    description="API for the Hospital Management System",
    version="1.0.0"
)

# Allow our React frontend to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(doctors_router)


@app.get("/")
def home():
    return {"message": "Hospital Management API is running!"}
