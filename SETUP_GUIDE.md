# LoanFlow - Complete Setup Guide

This guide will help you set up both the frontend and backend for the LoanFlow AI-powered loan application system.

## Project Structure

```
EYT/
├── loanflow-ai-hub/          # Frontend (React + Vite)
├── backend/                   # Backend (FastAPI + Multi-Agent System)
├── ai-pipelines/              # AI Pipeline Components
│   ├── agents/                # Specialized agent implementations
│   └── subagents/             # Granular subagent components
├── backend_prompt.md          # Backend specification
└── SETUP_GUIDE.md            # This file
```

## Prerequisites

- **Node.js** 18+ (for frontend)
- **Python** 3.9+ (for backend)
- **npm** or **yarn** (for frontend)
- **pip** (for backend)
- **OpenAI API Key** (for GPT-4 Turbo)

## Quick Start

### 1. Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment (Windows)
venv\Scripts\activate

# Activate virtual environment (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# Run the server
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

Backend will be available at: `http://localhost:8000`

### 2. Frontend Setup

```bash
# Navigate to frontend directory
cd loanflow-ai-hub

# Install dependencies
npm install

# Start development server
npm run dev
```

Frontend will be available at: `http://localhost:5173`

## Detailed Backend Setup

### Step 1: Environment Configuration

Create a `.env` file in the `backend/` directory with the following:

```env
OPENAI_API_KEY=your_anthropic_api_key_here
GOOGLE_ADK_API_KEY=your_google_adk_api_key_here
ENVIRONMENT=development
DEBUG=true
PORT=8000
HOST=0.0.0.0
```

**Getting an OpenAI API Key:**
1. Visit: https://platform.openai.com/
2. Sign up or log in
3. Navigate to API Keys section
4. Create a new API key
5. Copy and paste into `.env` file

### Step 2: Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

**Dependencies include:**
- FastAPI (Web framework)
- Uvicorn (ASGI server)
- OpenAI (GPT-4 API client)
- python-dotenv (Environment variable management)
- websockets (WebSocket support)
- pydantic (Data validation)

### Step 3: Test the Setup

Run the import test script:

```bash
python test_imports.py
```

If all imports are successful, you'll see:
```
✅ All imports successful!
🎉 Backend is ready to run!
```

### Step 4: Start the Backend

**Option 1: Using uvicorn directly**
```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

**Option 2: Using the Python script**
```bash
python app.py
```

**Option 3: Using the batch script (Windows)**
```bash
run.bat
```

### Step 5: Verify Backend is Running

Open your browser and visit:
- API Root: http://localhost:8000/
- Health Check: http://localhost:8000/health
- API Documentation: http://localhost:8000/docs (auto-generated Swagger UI)

## Detailed Frontend Setup

### Step 1: Navigate to Frontend

```bash
cd loanflow-ai-hub
```

### Step 2: Install Dependencies

```bash
npm install
```

### Step 3: Configure API Endpoint (if needed)

If your backend is running on a different port or host, update the WebSocket connection URL in your frontend code.

### Step 4: Start Development Server

```bash
npm run dev
```

The frontend will be available at: `http://localhost:5173`

## Testing the Complete Flow

### 1. Create a Session

**Using cURL:**
```bash
curl -X POST http://localhost:8000/sessions/create \
  -H "Content-Type: application/json" \
  -d '{"loan_type": "personal"}'
```

**Response:**
```json
{
  "session_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "loan_type": "personal",
  "phase": "sales",
  "status": "sales_pending"
}
```

### 2. Connect via WebSocket

Using JavaScript in browser console:

```javascript
const sessionId = 'your-session-id-here';
const ws = new WebSocket(`ws://localhost:8000/ws/${sessionId}`);

ws.onopen = () => {
  console.log('Connected!');
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Agent:', data.agent);
  console.log('Message:', data.content);
};

// Send a message
ws.send(JSON.stringify({
  type: 'user_message',
  content: 'I need a personal loan'
}));
```

### 3. Sample Conversation Flow

Here's a complete test conversation:

```
User: Hi, I need a personal loan
Agent: [Sales greeting and introduction]

User: Yes, I'm ready to proceed with KYC
Agent: [Transitions to KYC phase]

User: My name is Rahul Kumar
Agent: [Acknowledges and asks for PAN]

User: ABCDE1234F
Agent: [Validates PAN and asks for Aadhaar]

User: 123456789012
Agent: [Validates Aadhaar and asks for DOB]

User: 1990-05-15
Agent: [Validates age and asks for address]

User: Flat 101, Park Tower, Mumbai 400001
Agent: [Completes KYC and transitions to Underwriting]

User: I'm employed
Agent: [Asks for monthly income]

User: ₹150000
Agent: [Asks for existing loans]

User: No existing loans
Agent: [Asks for loan amount]

User: ₹500000
Agent: [Calculates credit score and transitions to Decision]

Agent: [Makes approval decision]

User: Yes, proceed with signing
Agent: [Generates sanction documents]

User: Done
Agent: [Completes LOS integration and disbursement]
```

## Architecture Overview

### Backend Agent Flow

```
User Message → Master Agent → Phase Agent → Subagent → Response
                    ↓
            Session Management
                    ↓
            Phase Transitions
```

### Agent Phases

1. **Sales Engagement** (4 subagents)
   - Persuasion, Product Recommend, Offer Calculator, Objection Handler

2. **KYC & Verification** (4 subagents)
   - CRM Query, Doc OCR, Compliance Check, Fraud Detector

3. **Underwriting & Credit** (3 subagents)
   - Credit Scorer, EMI Agent, Risk Assessor

4. **Decision / Policy** (3 subagents)
   - Rules Agent, Exception Detector, LLM Explanation

5. **Sanction / Document** (3 subagents)
   - PDF Gen, E-signature, Email/SMS

6. **LOS Integration** (3 subagents)
   - Payment Agent, RBI Compliance, Data Mapper

### Frontend Components

- Chat interface with session management
- Agent status panel showing current phase
- Real-time WebSocket communication
- Responsive design for mobile and desktop

## Troubleshooting

### Backend Issues

**Problem:** `ModuleNotFoundError: No module named 'anthropic'`
- **Solution:** Run `pip install -r requirements.txt` in virtual environment

**Problem:** `WebSocket connection failed`
- **Solution:** Ensure backend is running and session exists

**Problem:** `API key not found`
- **Solution:** Check `.env` file has `OPENAI_API_KEY` set

**Problem:** Import errors
- **Solution:** Run `python test_imports.py` to diagnose

### Frontend Issues

**Problem:** `Cannot connect to WebSocket`
- **Solution:** Ensure backend is running on port 8000

**Problem:** `Module not found`
- **Solution:** Run `npm install` in frontend directory

**Problem:** CORS errors
- **Solution:** Backend CORS is configured for localhost:5173. Update if needed.

## Production Deployment

### Backend

1. **Use production ASGI server:**
   ```bash
   uvicorn app:app --host 0.0.0.0 --port 8000 --workers 4
   ```

2. **Add reverse proxy:** Use Nginx or Caddy

3. **Use production database:** Replace in-memory storage with PostgreSQL

4. **Enable HTTPS:** Use Let's Encrypt or Cloudflare

5. **Add monitoring:** DataDog, New Relic, or Sentry

### Frontend

1. **Build for production:**
   ```bash
   npm run build
   ```

2. **Deploy static files:** Use Vercel, Netlify, or S3 + CloudFront

3. **Update API endpoints:** Point to production backend URL

## API Documentation

Once the backend is running, visit:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

## Support

For questions or issues:
- Backend documentation: `backend/README.md`
- AI Pipelines: `ai-pipelines/README.md`
- Frontend: `loanflow-ai-hub/README.md`

## License

Proprietary - LoanFlow © 2025
