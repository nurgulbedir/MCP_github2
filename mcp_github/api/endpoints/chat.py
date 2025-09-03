from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Any
import json

from llm.orchestrator import run_orchestration, run_orchestration_stream
from exceptions.custom_exceptions import CustomAPIException

router = APIRouter()

class ChatRequest(BaseModel):
    message: str
    chat_history: List[Dict[str, Any]] = []

class ChatResponse(BaseModel):
    reply: str

@router.post("/query", response_model=ChatResponse)
async def handle_chat_query(request: ChatRequest):
    try:
        final_reply = await run_orchestration(
            user_message=request.message,
            chat_history=request.chat_history
        )
        return ChatResponse(reply=final_reply)
    except CustomAPIException as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    except Exception as e:
        print(f"!!! /query ENDPOINT KRİTİK HATASI: {type(e).__name__} - {e} !!!")
        raise HTTPException(status_code=500, detail="Endpoint'te beklenmedik bir sunucu hatası oluştu.")

@router.post("/stream")
async def handle_chat_stream(request: ChatRequest):
    async def stream_generator():
        try:
            async for chunk in run_orchestration_stream(
                    user_message=request.message,
                    chat_history=request.chat_history
            ):
                yield chunk
        except Exception as e:
            yield json.dumps({"error": "Stream sırasında bir sunucu hatası oluştu.", "detail": str(e)})

    return StreamingResponse(stream_generator(), media_type="text/event-stream")
