import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from api.schemas import PredictionRequest, PredictionResponse
from api.model import model, predict

logger = logging.getLogger("uvicorn.error")

# TP7 : le RAG est facultatif. L'image Docker du TP6 ne contient ni rag/ ni ses
# bibliothèques : sans elles, l'API de sentiment démarre sans les routes /v1/rag.
try:
    from api.rag_router import router as rag_router
    from rag.generate import RagPipeline
except ModuleNotFoundError as err:
    rag_router = None
    logger.warning("Routes /v1/rag désactivées : module %s absent", err.name)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if rag_router is not None:
        app.state.rag = RagPipeline()  # embeddings, index et client LLM, créés une seule fois
    yield


app = FastAPI(title="Sentiment API", lifespan=lifespan)
if rag_router is not None:
    app.include_router(rag_router)

@app.get("/health")
def health():
    return {
        "status": "OK",
        "model": f"tfidf-logreg (TP2, models/sentiment.joblib)"
    }

@app.post("/predict", response_model=PredictionResponse)
def predict_endpoint(request: PredictionRequest):
    result = predict(request.text)
    return {
        "text": request.text,
        "label": result["label"],
        "score": result["score"]
    }