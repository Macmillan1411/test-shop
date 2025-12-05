import time

from fastapi import FastAPI, Request

from app.core.logger import logger


app = FastAPI(
    title="Restaurant Booking",
    description="API-сервис бронирования столиков в ресторане",
)
