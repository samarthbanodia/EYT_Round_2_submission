"""
LoanFlow Multi-Agent Backend

FastAPI application with WebSocket support for real-time agent communication.

Tech Stack:
- FastAPI + Uvicorn
- Google ADK (Agent Development Kit)
- Claude 3.5 Sonnet (Anthropic API)
- WebSocket for real-time communication
- In-memory session storage (MVP)
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import json
import uuid
from datetime import datetime
import os
from dotenv import load_dotenv

# Import master agent
from agents.master_agent import MasterAgent

load_dotenv()

# Initialize FastAPI app
app = FastAPI(
    title="LoanFlow API",
    description="Multi-Agent Loan Processing System",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize master agent (global singleton)
master_agent = MasterAgent()

print("🚀 LoanFlow Backend Starting...")
print(f"📅 Server Time: {datetime.now().isoformat()}")


# ============ REST ENDPOINTS ============

@app.get("/")
async def root():
    """Root endpoint - API information."""
    return {
        "name": "LoanFlow API",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "endpoints": {
            "health": "/health",
            "create_session": "POST /sessions/create",
            "get_session": "GET /sessions/{session_id}",
            "list_sessions": "GET /admin/sessions",
            "websocket": "WS /ws/{session_id}"
        }
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    }


@app.post("/sessions/create")
async def create_session(data: dict):
    """
    Create a new loan application session.

    Request Body:
    {
        "loan_type": "personal" | "business"
    }

    Response:
    {
        "session_id": "uuid",
        "loan_type": "personal",
        "phase": "sales"
    }
    """
    loan_type = data.get("loan_type")

    if not loan_type or loan_type not in ["personal", "business"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid loan type. Must be 'personal' or 'business'"
        )

    session_id = str(uuid.uuid4())

    # Create session in master agent
    session = {
        "id": session_id,
        "loan_type": loan_type,
        "phase": "sales",
        "status": "sales_pending",
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "data": {"loan_type": loan_type},
        "history": []
    }

    master_agent.sessions[session_id] = session

    print(f"✅ New session created: {session_id} ({loan_type})")

    return {
        "session_id": session_id,
        "loan_type": loan_type,
        "phase": "sales",
        "status": "sales_pending",
        "created_at": session["created_at"]
    }


@app.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """
    Get session details.

    Response:
    {
        "id": "uuid",
        "phase": "sales",
        "status": "sales_pending",
        "data": {...},
        "created_at": "iso-timestamp",
        "updated_at": "iso-timestamp"
    }
    """
    session = master_agent.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Return session without full history to reduce payload size
    return {
        "id": session["id"],
        "phase": session["phase"],
        "status": session["status"],
        "data": session.get("data", {}),
        "created_at": session["created_at"],
        "updated_at": session["updated_at"],
        "history_count": len(session.get("history", []))
    }


@app.get("/admin/sessions")
async def list_sessions():
    """
    List all active sessions (admin endpoint).

    Response:
    {
        "sessions": [
            {
                "id": "uuid",
                "phase": "sales",
                "status": "sales_pending",
                "created_at": "iso-timestamp"
            }
        ],
        "total": 10
    }
    """
    sessions = master_agent.list_sessions()

    return {
        "sessions": sessions,
        "total": len(sessions),
        "timestamp": datetime.now().isoformat()
    }


@app.delete("/admin/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session (admin endpoint)."""
    if session_id in master_agent.sessions:
        del master_agent.sessions[session_id]
        return {"message": "Session deleted", "session_id": session_id}
    else:
        raise HTTPException(status_code=404, detail="Session not found")


# ============ WEBSOCKET ENDPOINT ============

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time agent communication.

    Client sends:
    {
        "type": "user_message",
        "content": "Hello, I need a loan"
    }

    Server sends:
    {
        "type": "agent_message",
        "content": "Hi! I'm here to help...",
        "phase": "sales",
        "status": "sales_pending",
        "agent": "Sales Engagement Agent",
        "subagent": "Persuasion Agent",
        "decision": null,
        "timestamp": "iso-timestamp"
    }
    """
    await websocket.accept()
    print(f"🔌 WebSocket connected: {session_id}")

    # Check if session exists
    session = master_agent.get_session(session_id)
    if not session:
        await websocket.send_json({
            "type": "error",
            "content": "Session not found. Please create a session first.",
            "timestamp": datetime.now().isoformat()
        })
        await websocket.close(code=1008)  # Policy violation
        return

    try:
        # Send initial greeting from Sales agent
        print(f"📨 Sending initial greeting for session: {session_id}")
        initial_response = await master_agent.handle_user_message(session_id, "Hi")
        await websocket.send_json(initial_response)

        # Main message loop
        while True:
            # Receive message from client
            data = await websocket.receive_text()

            try:
                message_data = json.loads(data)
                message_type = message_data.get("type", "user_message")
                user_message = message_data.get("content", "")

                if not user_message:
                    await websocket.send_json({
                        "type": "error",
                        "content": "Empty message received",
                        "timestamp": datetime.now().isoformat()
                    })
                    continue

                print(f"📩 Received from {session_id}: {user_message[:50]}...")

                # Process through master agent
                response = await master_agent.handle_user_message(session_id, user_message)

                print(f"📤 Sending to {session_id}: {response.get('agent')} > {response.get('subagent')}")

                # Send response back to client
                await websocket.send_json(response)

            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "content": "Invalid JSON format",
                    "timestamp": datetime.now().isoformat()
                })

            except Exception as e:
                print(f"❌ Error processing message: {e}")
                import traceback
                traceback.print_exc()

                await websocket.send_json({
                    "type": "error",
                    "content": "An error occurred while processing your message. Please try again.",
                    "timestamp": datetime.now().isoformat()
                })

    except WebSocketDisconnect:
        print(f"🔌 WebSocket disconnected: {session_id}")

    except Exception as e:
        print(f"❌ WebSocket error for {session_id}: {e}")
        import traceback
        traceback.print_exc()

        try:
            await websocket.close(code=1011)  # Internal error
        except:
            pass


# ============ ERROR HANDLERS ============

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "timestamp": datetime.now().isoformat()
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions."""
    print(f"❌ Unhandled exception: {exc}")
    import traceback
    traceback.print_exc()

    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "timestamp": datetime.now().isoformat()
        }
    )


# ============ STARTUP/SHUTDOWN EVENTS ============

@app.on_event("startup")
async def startup_event():
    """Run on application startup."""
    print("✅ LoanFlow Backend Ready!")
    print(f"📊 Master Agent initialized")
    print(f"🌐 WebSocket endpoint: /ws/{{session_id}}")
    print(f"🔗 REST API: /sessions/create, /sessions/{{session_id}}")


@app.on_event("shutdown")
async def shutdown_event():
    """Run on application shutdown."""
    print("👋 LoanFlow Backend Shutting Down...")
    print(f"📊 Total sessions processed: {len(master_agent.sessions)}")


# ============ MAIN ENTRY POINT ============

if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "0.0.0.0")

    print(f"🚀 Starting server on {host}:{port}")

    uvicorn.run(
        "app:app",
        host=host,
        port=port,
        reload=True,  # Enable auto-reload for development
        log_level="info"
    )
