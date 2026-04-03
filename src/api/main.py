import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes.workflows import router as workflows_router
from src.api.routes.runs import router as runs_router
from src.api.routes.inspect import router as inspect_router, runs_inspect_router
from src.api.routes.kpis import router as kpis_router
from src.api.routes.kpis import router as kpis_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")

app = FastAPI(
    title="AI Workflow Compiler",
    description="Natural language → workflow DAG parser powered by GPT-4o",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(workflows_router)
app.include_router(runs_router)
app.include_router(inspect_router)
app.include_router(runs_inspect_router)
app.include_router(kpis_router)
app.include_router(kpis_router)


@app.get("/health", tags=["health"])
async def health() -> dict:
    return {"status": "ok"}
