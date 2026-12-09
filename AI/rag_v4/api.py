
import logging
import torch

from contextlib import asynccontextmanager
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from context_chat import NetAIRAGChat


# =====================================
# 1. CONFIGURATION
# =====================================

MODEL_NAME = "NetAI-QLoRA-1.5B-v4"

API_VERSION = "2.0.0"

MAX_HISTORY_TURNS = 3

logger = logging.getLogger("uvicorn.error")

model_lock = Lock()


# =====================================
# 2. REQUEST MODELS
# =====================================

class HistoryMessage(BaseModel):

    role: Literal["user", "assistant", "model"]

    content: str = Field(
        min_length=1,
        max_length=8000
    )


class ChatRequest(BaseModel):

    message: str = Field(
        min_length=1,
        max_length=4000
    )

    diagnostic_history: list[str] | None = Field(default=None, max_length=64)

    history: list[HistoryMessage] = Field(
        default_factory=list,
        max_length=12
    )


# =====================================
# 3. LOAD AI MODEL
# =====================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    print("\n" + "=" * 60)
    print("NETAI - LOCAL AI API")
    print("=" * 60)

    print("Loading AI system...")

    chatbot = NetAIRAGChat()

    chatbot.rag_enabled = True
    chatbot.validation_enabled = True

    app.state.chatbot = chatbot

    print("\nNetAI API is ready.")

    print("Model:", MODEL_NAME)

    print("RAG: Enabled")

    print(
        "Validator:",
        getattr(
            chatbot.validator,
            "version",
            "unknown"
        )
    )

    print("=" * 60)

    try:

        yield

    finally:

        chatbot.clear_history()

        app.state.chatbot = None

        del chatbot

        if torch.cuda.is_available():

            torch.cuda.empty_cache()

        print("NetAI API stopped.")


# =====================================
# 4. CREATE FASTAPI
# =====================================

app = FastAPI(

    title="NetAI Local AI API",

    description=(
        "Network troubleshooting assistant "
        "using LoRA, RAG and Answer Validator"
    ),

    version=API_VERSION,

    lifespan=lifespan
)


# =====================================
# 5. PREPARE CONVERSATION HISTORY
# =====================================

def prepare_history(history):

    messages = []

    for item in history:

        role = item.role

        if role == "model":

            role = "assistant"

        content = item.content.strip()

        if not content:

            continue

        messages.append({

            "role": role,

            "content": content
        })

    pairs = []

    pending_user = None

    for item in messages:

        if item["role"] == "user":

            pending_user = item

        elif (
            item["role"] == "assistant"
            and pending_user is not None
        ):

            pairs.append([

                pending_user,

                item
            ])

            pending_user = None

    pairs = pairs[-MAX_HISTORY_TURNS:]

    return [

        message

        for pair in pairs

        for message in pair
    ]


# =====================================
# 6. ROOT ENDPOINT
# =====================================

@app.get("/")
def root():

    return {

        "success": True,

        "service": "NetAI Local AI API",

        "version": API_VERSION,

        "model": MODEL_NAME,

        "status": "running"
    }


# =====================================
# 7. HEALTH CHECK
# =====================================

@app.get("/health")
def health():

    chatbot = app.state.chatbot

    cuda_available = torch.cuda.is_available()

    gpu_name = (

        torch.cuda.get_device_name(0)

        if cuda_available

        else None
    )

    return {

        "success": True,

        "status": "ready",

        "model_loaded": chatbot is not None,

        "model": MODEL_NAME,

        "device": (
            "cuda" if cuda_available else "cpu"
        ),

        "gpu": gpu_name,

        "rag_enabled": chatbot.rag_enabled,

        "validation_enabled":
            chatbot.validation_enabled,

        "validator_version": getattr(

            chatbot.validator,

            "version",

            "unknown"
        )
    }


# =====================================
# 8. CHAT ENDPOINT
# =====================================

@app.post("/chat")
def chat(request: ChatRequest):

    question = request.message.strip()

    if not question:

        raise HTTPException(

            status_code=400,

            detail="Message must not be empty"
        )

    if request.diagnostic_history is not None and any(
        len(item) > 4000 for item in request.diagnostic_history
    ):
        raise HTTPException(status_code=400, detail="Diagnostic history item too long")

    chatbot = app.state.chatbot

    if chatbot is None:

        raise HTTPException(

            status_code=503,

            detail="AI model is not ready"
        )

    # Prevent simultaneous generation
    # and conversation history mixing.

    with model_lock:

        try:

            chatbot.clear_history()

            chatbot.history = prepare_history(
                request.history
            )

            chatbot.diagnostic_history = (
                None if request.diagnostic_history is None else
                [{"role": "user", "content": item} for item in request.diagnostic_history]
            )

            chatbot.rag_enabled = True

            chatbot.validation_enabled = True

            result = chatbot.answer(question)

            sources = [

                {

                    "id": item["id"],

                    "title": item["title"],

                    "score": item["score"]
                }

                for item in result["knowledge"]
            ]

            return {

                "success": True,

                "response": result["answer"],

                "model": MODEL_NAME,

                "sources": sources,

                "fallback_used":
                    result["fallback_used"],

                "validation_passed":
                    result["validation_passed"],

                "performance": {

                    "retrieval_time":
                        result["retrieval_time"],

                    "generation_time":
                        result["generation_time"],

                    "validation_time":
                        result["validation_time"],

                    "total_time":
                        result["total_time"],

                    "input_tokens":
                        result["input_tokens"],

                    "generated_tokens":
                        result["generated_tokens"],

                    "reached_token_limit":
                        result["reached_token_limit"]
                }
            }

        except ValueError:

            raise HTTPException(

                status_code=400,

                detail="Invalid input or input too long"
            )

        except Exception:

            logger.exception(
                "NetAI generation error"
            )

            raise HTTPException(

                status_code=500,

                detail="NetAI could not process request"
            )

        finally:

            chatbot.diagnostic_history = None
            chatbot.clear_history()


# =====================================
# 9. START API SERVER
# =====================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(

        app,

        host="127.0.0.1",

        port=8000,

        workers=1
    )

