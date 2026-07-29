from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.user import User
from app.models.chat_session import ChatSession
from app.models.cv import CV
from app.auth.dependencies import get_current_user
from app.services.llm_router import chat_with_agent

router = APIRouter(prefix="/api/chat", tags=["chat"])

class ChatStartRequest(BaseModel):
    initial_message: str | None = None

class ChatMessageRequest(BaseModel):
    session_id: str
    message: str

SYSTEM_PROMPT = """You are an expert Career Counselor and Resume Writer. 
Your goal is to interview the user to build a professional CV from scratch.
Be conversational, encouraging, and ask one question at a time to gather:
1. Contact info
2. Professional summary
3. Work experience
4. Education
5. Skills

As you gather this information, USE THE `update_cv_data` TOOL to save the structured data.
Do not just output JSON in your response. Converse naturally, and when you have enough info, call the tool in the background.
If the user asks for advice, provide it concisely.
"""

@router.post("/start")
async def start_chat(
    req: ChatStartRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Create a new empty CV placeholder
    import json
    new_cv = CV(
        user_id=user.id,
        original_filename="AI_Created_CV",
        raw_text="",
        cv_data_json="{}"
    )
    db.add(new_cv)
    await db.commit()

    # Create the chat session
    session = ChatSession(
        user_id=user.id,
        cv_id=new_cv.id,
        messages_json=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "assistant", "content": "Hi! I'm your AI Career Counselor. Let's build a great CV together. To start, what kind of roles are you targeting, and what is your current job title?"}
        ]
    )
    db.add(session)
    await db.commit()

    return {
        "session_id": session.id,
        "cv_id": new_cv.id,
        "messages": [m for m in session.messages_json if m["role"] != "system"]
    }

@router.post("/message")
async def send_message(
    req: ChatMessageRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(ChatSession).where(ChatSession.id == req.session_id, ChatSession.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")

    # Append user message
    messages = list(session.messages_json)
    messages.append({"role": "user", "content": req.message})
    
    # Call agent
    response_text, cv_data = await chat_with_agent(
        messages=messages,
        user_id=user.id,
        db=db
    )

    # Append assistant response
    messages.append({"role": "assistant", "content": response_text})
    session.messages_json = messages

    # If the agent called the tool to update CV data
    if cv_data and session.cv_id:
        cv_result = await db.execute(select(CV).where(CV.id == session.cv_id))
        cv = cv_result.scalar_one_or_none()
        if cv:
            import json
            # Merge with existing cv_data_json or overwrite
            current_data = json.loads(cv.cv_data_json) if cv.cv_data_json else {}
            # Update current_data with whatever the tool extracted
            for k, v in cv_data.items():
                if v: # Only update if not empty
                    current_data[k] = v
            
            cv.cv_data_json = json.dumps(current_data)

    await db.commit()

    # Fetch updated CV data to return to frontend
    updated_cv = None
    if session.cv_id:
        cv_result = await db.execute(select(CV).where(CV.id == session.cv_id))
        cv = cv_result.scalar_one_or_none()
        if cv and cv.cv_data_json:
            import json
            updated_cv = json.loads(cv.cv_data_json)

    return {
        "messages": [m for m in session.messages_json if m["role"] != "system"],
        "cv_data": updated_cv
    }
