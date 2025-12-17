# LoanFlow Backend - Multi-Agent Loan Processing System

A sophisticated multi-agent loan processing system built with FastAPI, Google ADK, and OpenAI GPT-4.

## Architecture Overview

### Tech Stack
- **Framework:** FastAPI + Uvicorn
- **Agent Framework:** Google ADK (Agent Development Kit)
- **LLM:** GPT-4 Turbo (OpenAI API)
- **Session Storage:** In-memory (MVP)
- **Communication:** WebSocket (real-time) + REST (fallback)

### Agent Architecture

```
Master Agent (Orchestrator)
│
├── Phase 1: Sales Engagement Agent
│   ├── Persuasion Agent
│   ├── Product Recommend Agent
│   ├── Offer Calculator Agent
│   └── Objection Handler Agent
│
├── Phase 2: KYC & Verification Agent
│   ├── CRM Query Agent
│   ├── Doc OCR Agent
│   ├── Compliance Check Agent
│   └── Fraud Detector Agent
│
├── Phase 3: Underwriting & Credit Agent
│   ├── Credit Scorer Agent
│   ├── EMI Agent
│   └── Risk Assessor Agent
│
├── Phase 4: Decision / Policy Agent
│   ├── Rules Agent
│   ├── Exception Detector Agent
│   └── LLM Explanation Agent
│
├── Phase 5: Sanction / Document Agent
│   ├── PDF Gen Agent
│   ├── E-signature Agent
│   └── Email/SMS Agent
│
└── Phase 6: LOS Integration Agent
    ├── Payment Agent
    ├── RBI Compliance Agent
    └── Data Mapper Agent
```

## Setup Instructions

### Prerequisites
- Python 3.9+
- pip
- Virtual environment (recommended)

### Installation

1. **Navigate to backend directory:**
   ```bash
   cd backend
   ```

2. **Create and activate virtual environment:**
   ```bash
   # Windows
   python -m venv venv
   venv\Scripts\activate

   # macOS/Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   - Copy `.env.example` to `.env`
   - Add your API keys:
     ```
     OPENAI_API_KEY=your_openai_api_key_here
     GOOGLE_ADK_API_KEY=your_google_adk_api_key_here
     ```

### Running the Server

**Development mode (with auto-reload):**
```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

**Production mode:**
```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --workers 4
```

**Using the Python script directly:**
```bash
python app.py
```

The server will start at: `http://localhost:8000`

## API Documentation

### REST Endpoints

#### Health Check
```http
GET /health
```

Response:
```json
{
  "status": "healthy",
  "timestamp": "2025-12-17T23:00:00",
  "version": "1.0.0"
}
```

#### Create Session
```http
POST /sessions/create
Content-Type: application/json

{
  "loan_type": "personal"
}
```

Response:
```json
{
  "session_id": "uuid",
  "loan_type": "personal",
  "phase": "sales",
  "status": "sales_pending",
  "created_at": "2025-12-17T23:00:00"
}
```

#### Get Session
```http
GET /sessions/{session_id}
```

Response:
```json
{
  "id": "uuid",
  "phase": "sales",
  "status": "sales_pending",
  "data": {...},
  "created_at": "2025-12-17T23:00:00",
  "updated_at": "2025-12-17T23:05:00"
}
```

#### List All Sessions (Admin)
```http
GET /admin/sessions
```

Response:
```json
{
  "sessions": [...],
  "total": 10,
  "timestamp": "2025-12-17T23:00:00"
}
```

### WebSocket Endpoint

#### Connect
```
WS /ws/{session_id}
```

**Client Message Format:**
```json
{
  "type": "user_message",
  "content": "I need a personal loan"
}
```

**Server Message Format:**
```json
{
  "type": "agent_message",
  "content": "Hi! I'm here to help you with your loan application...",
  "phase": "sales|kyc|underwriting|decision|sanction|los|done",
  "status": "sales_pending|kyc_complete|...",
  "agent": "Sales Engagement Agent",
  "subagent": "Persuasion Agent",
  "decision": null,
  "timestamp": "2025-12-17T23:00:00"
}
```

## Application Flow

### Phase 1: Sales Engagement
- Warm greeting and rapport building
- Confirm loan type (Personal/Business)
- Product recommendations
- Address objections and concerns
- Set expectations for KYC

### Phase 2: KYC & Verification
- Collect: Full Name, PAN, Aadhaar, DOB, Address
- Validate formats and compliance
- Check CRM for prior relationship
- Run fraud detection
- Transition to underwriting

### Phase 3: Underwriting & Credit
- Collect: Employment, Income, Existing Loans, Requested Amount
- Calculate credit score (300-900)
- Compute EMI options (24, 36, 60 months)
- Assess DTI (Debt-to-Income) ratio
- Assign risk bucket (Low/Medium/High)

### Phase 4: Decision / Policy
- Apply deterministic approval rules
- Generate LLM-based explanation
- Output: Approved/Conditional/Rejected
- Determine interest rate and approved amount

### Phase 5: Sanction / Document
- Generate sanction letter (PDF)
- Setup e-signature flow
- Send email/SMS notifications
- Wait for user confirmation

### Phase 6: LOS Integration
- Schedule payment (T+2 days)
- Run final RBI compliance checks
- Map data to LOS format
- Mark application as complete

## Project Structure

```
backend/
├── app.py                           # FastAPI application
├── agents/
│   ├── __init__.py
│   ├── master_agent.py              # Orchestrator
│   ├── sales_engagement_agent.py    # Phase 1
│   ├── kyc_agent.py                 # Phase 2
│   ├── underwriting_agent.py        # Phase 3
│   ├── decision_agent.py            # Phase 4
│   ├── sanction_agent.py            # Phase 5
│   └── los_agent.py                 # Phase 6
├── utils/
│   ├── __init__.py
│   └── adk_helpers.py               # Tool definitions
├── requirements.txt
├── .env
├── .env.example
└── README.md
```

## Testing

### Manual Testing via WebSocket

You can use tools like:
- **Postman** - has WebSocket support
- **wscat** - command-line WebSocket client
- **Browser Console** - using JavaScript WebSocket API

Example using JavaScript:
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/YOUR_SESSION_ID');

ws.onmessage = (event) => {
  console.log('Received:', JSON.parse(event.data));
};

ws.send(JSON.stringify({
  type: 'user_message',
  content: 'I need a personal loan of 5 lakhs'
}));
```

### Sample Conversation Flow

1. **Create Session:**
   ```bash
   curl -X POST http://localhost:8000/sessions/create \
     -H "Content-Type: application/json" \
     -d '{"loan_type": "personal"}'
   ```

2. **Connect via WebSocket** using session ID

3. **Sample User Messages:**
   - "Hi, I need a personal loan"
   - "Yes, I'm ready to proceed with KYC"
   - "My name is Rahul Kumar"
   - "ABCDE1234F" (PAN)
   - "123456789012" (Aadhaar)
   - "1990-05-15" (DOB)
   - "Flat 101, Park Tower, Mumbai 400001" (Address)
   - "I'm employed"
   - "₹150000" (Monthly income)
   - "No existing loans"
   - "₹500000" (Loan amount)
   - "Yes, proceed with signing"

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `OPENAI_API_KEY` | OpenAI API key for GPT-4 | Yes |
| `GOOGLE_ADK_API_KEY` | Google ADK API key | No (mock for MVP) |
| `ENVIRONMENT` | development/production | No |
| `DEBUG` | true/false | No |
| `PORT` | Server port (default: 8000) | No |
| `HOST` | Server host (default: 0.0.0.0) | No |

## Development

### Adding a New Agent

1. Create agent file in `agents/` directory
2. Implement `run(session, user_message)` method
3. Return standardized response format
4. Register in `master_agent.py`

### Adding a New Tool

1. Define tool in `utils/adk_helpers.py` - add to `TOOLS` dict
2. Implement tool function in `call_tool()`
3. Use tool in agent via `call_tool()` function

## Production Considerations

For production deployment, consider:

1. **Database:** Replace in-memory storage with PostgreSQL/MongoDB
2. **Authentication:** Add JWT-based auth for sessions
3. **Rate Limiting:** Implement rate limiting on endpoints
4. **Logging:** Add structured logging (ELK stack)
5. **Monitoring:** Add APM tools (DataDog, New Relic)
6. **Scaling:** Use Redis for session storage + load balancer
7. **Security:** Add HTTPS, input validation, SQL injection prevention
8. **CI/CD:** Setup automated testing and deployment pipeline

## Troubleshooting

### Common Issues

**Issue:** `ModuleNotFoundError: No module named 'anthropic'`
- **Solution:** Run `pip install -r requirements.txt`

**Issue:** `WebSocket connection failed`
- **Solution:** Ensure session exists. Create session via REST API first.

**Issue:** `API key not found`
- **Solution:** Check `.env` file has correct `OPENAI_API_KEY`

**Issue:** Agent not responding
- **Solution:** Check server logs for errors. Ensure API key is valid.

## License

Proprietary - LoanFlow © 2025

## Support

For issues and questions, contact: support@loanflow.ai
