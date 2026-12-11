
from fastapi import FastAPI

from backend.routes.doctors import router as doctors_router

app = FastAPI(
    title="Hospital Management API",
    description="API for the Hospital Management System",
    version="1.0.0"
)

app.include_router(doctors_router)


@app.get("/")
def home():
    return {
        "message": "Hospital Management API is running!"
    }
