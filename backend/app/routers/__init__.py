"""
FastAPI routers for the Co-Parenting AI application.
"""

from app.routers.scenarios import router as scenarios_router
from app.routers.personas import router as personas_router
from app.routers.negotiations import router as negotiations_router
from app.routers.evaluations import router as evaluations_router
from app.routers.experiments import router as experiments_router

__all__ = [
    "scenarios_router",
    "personas_router",
    "negotiations_router",
    "evaluations_router",
    "experiments_router",
]
