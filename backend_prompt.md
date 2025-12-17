# BACKEND PROMPT - LoanFlow Multi-Agent Backend (Google ADK)

**CRITICAL INSTRUCTION:** Before you start implementing, read the entire Frontend specification section below. Match your backend response format EXACTLY to what the frontend expects from WebSocket messages. Adapt your agent outputs accordingly.

---

## FRONTEND INTEGRATION (READ THIS FIRST!)

The frontend (`/chat/:sessionId` page) expects WebSocket messages in this exact format:

```json
{
  "type": "agent_message",
  "content": "Conversational string for the user to read",
  "phase": "sales|kyc|underwriting|decision|sanction|los|done",
  "status": "sales_pending|sales_complete|kyc_pending|kyc_complete|credit_pending|credit_complete|decision_made|sanction_pending|sanction_complete|los_pending|los_complete",
  "agent": "Sales Engagement Agent",
  "subagent": "Product Recommend Agent",
  "decision": null || { "status": "approved|rejected", "approved_amount": 500000, ... },
  "timestamp": "2025-12-17T23:00:00"
}
```

The frontend also renders an **Agent Status Panel** on the right showing stages and subagents:

```
1. Sales Engagement Agent
   - Persuasion, Product Recommend, Offer Calculator, Objection Handler
2. KYC & Verification Agent
   - CRM Query, Doc OCR, Compliance Check, Fraud Detector
3. Underwriting & Credit Agent
   - Credit Scorer, EMI Agent, Risk Assessor
4. Decision / Policy Agent
   - Rules Agent, Exception Detector, LLM Explanation
5. Sanction / Document Agent
   - PDF Gen, E-sign, Email/SMS
6. LOS Integration Agent
   - Payment, Compliance, Data Mapper
```

**Your agents must return messages with these exact agent/subagent names and phase names.**

---

## BACKEND ARCHITECTURE OVERVIEW

### Tech Stack
- **Framework:** FastAPI + Uvicorn
- **Agent Framework:** Google ADK (Agent Development Kit)
- **LLM:** Claude 3.5 Sonnet (Anthropic API)
- **Session Storage:** In-memory dict (MVP; can extend to PostgreSQL)
- **Communication:** WebSocket (real-time) + REST (fallback)

### Key Principles
1. **Google ADK for agent orchestration** – use ADK's built-in tool definitions, agent routing, and multi-step workflows.
2. **Extensive, well-structured prompts** – each agent has detailed system prompts that guide reasoning and output format.
3. **Sub-agent decomposition** – each high-level agent (e.g., KYC & Verification) internally delegates to sub-agents (CRM Query, OCR, Compliance Check, Fraud Detector).
4. **Session persistence** – track collected data, phase transitions, and decision history per session.
5. **Frontend-first design** – all agent outputs must match the WebSocket schema and agent/subagent names listed above.

---

## OVERALL FLOW (7 PHASES)

```
Phase 1: SALES ENGAGEMENT
├─ Subagent: Persuasion Agent (Claude-based conversation)
├─ Subagent: Product Recommend Agent (confirm loan type)
├─ Subagent: Offer Calculator Agent (suggest amount range)
└─ Subagent: Objection Handler Agent (address concerns)
   └─ Transition → KYC when user is ready

Phase 2: KYC & VERIFICATION
├─ Subagent: CRM Query Agent (check prior relationship)
├─ Subagent: Doc OCR Agent (extract ID info; mock for MVP)
├─ Subagent: Compliance Check Agent (validate formats, RBI rules)
└─ Subagent: Fraud Detector Agent (flag suspicious patterns)
   └─ Transition → UNDERWRITING when KYC passed

Phase 3: UNDERWRITING & CREDIT
├─ Subagent: Credit Scorer Agent (compute score from data)
├─ Subagent: EMI Agent (calculate EMI for different terms)
└─ Subagent: Risk Assessor Agent (assign risk bucket)
   └─ Transition → DECISION

Phase 4: DECISION / POLICY
├─ Subagent: Rules Agent (apply approval rules)
├─ Subagent: Exception Detector Agent (flag edge cases)
└─ Subagent: LLM Explanation Agent (Claude-based reasoning)
   └─ Transition → SANCTION

Phase 5: SANCTION / DOCUMENT
├─ Subagent: PDF Gen Agent (generate sanction letter)
├─ Subagent: E-signature Agent (setup e-sign flow)
└─ Subagent: Email/SMS Agent (notify applicant)
   └─ Transition → LOS

Phase 6: LOS INTEGRATION
├─ Subagent: Payment Agent (schedule payout)
├─ Subagent: RBI Compliance Agent (final compliance)
└─ Subagent: Data Mapper Agent (prepare LOS payload)
   └─ Transition → DONE

Phase 7: DONE
└─ Application complete
```

---

## MASTER AGENT (ORCHESTRATOR)

**File:** `agents/master_agent.py`

Responsibilities:
- Maintain per-session state (phase, collected data, decision).
- Route incoming user messages to the correct phase's agent.
- Use Google ADK to coordinate agent execution.
- Aggregate responses and send back unified WebSocket payload.
- Manage phase transitions based on agent outputs.

### Master Agent Core Logic

```python
class MasterAgent:
    def __init__(self):
        # Initialize all phase agents
        self.sales_agent = SalesEngagementAgent()
        self.kyc_agent = KYCVerificationAgent()
        self.underwriting_agent = UnderwritingCreditAgent()
        self.decision_agent = DecisionPolicyAgent()
        self.sanction_agent = SanctionDocumentAgent()
        self.los_agent = LOSIntegrationAgent()
        
        # Session store
        self.sessions = {}
    
    async def handle_user_message(self, session_id: str, user_message: str) -> dict:
        """
        Main entry point: route message to correct agent based on phase.
        Returns WebSocket-ready dict.
        """
        # Load or create session
        session = self.get_or_create_session(session_id)
        current_phase = session["phase"]
        
        # Route to phase agent
        if current_phase == "sales":
            agent_response = await self.sales_agent.run(session, user_message)
        elif current_phase == "kyc":
            agent_response = await self.kyc_agent.run(session, user_message)
        elif current_phase == "underwriting":
            agent_response = await self.underwriting_agent.run(session, user_message)
        elif current_phase == "decision":
            agent_response = await self.decision_agent.run(session, user_message)
        elif current_phase == "sanction":
            agent_response = await self.sanction_agent.run(session, user_message)
        elif current_phase == "los":
            agent_response = await self.los_agent.run(session, user_message)
        elif current_phase == "done":
            agent_response = {
                "message": "Your application is complete!",
                "phase": "done",
                "status": "complete",
                "agent": "System",
                "subagent": "None"
            }
        
        # Update session with agent's collected data
        if "session_updates" in agent_response:
            for key, value in agent_response["session_updates"].items():
                session["data"][key] = value
        
        # Check for phase transition
        if agent_response.get("transition_to_phase"):
            session["phase"] = agent_response["transition_to_phase"]
            session["updated_at"] = datetime.now().isoformat()
        
        # Save session
        self.sessions[session_id] = session
        
        # Return WebSocket-ready response
        return {
            "type": "agent_message",
            "content": agent_response["message"],
            "phase": session["phase"],
            "status": agent_response["status"],
            "agent": agent_response["agent"],
            "subagent": agent_response["subagent"],
            "decision": agent_response.get("decision"),
            "timestamp": datetime.now().isoformat()
        }
```

---

## SALES ENGAGEMENT AGENT

**File:** `agents/sales_engagement_agent.py`

### Purpose
Warm up the applicant, confirm loan type, provide product guidance, and address any concerns before moving to KYC.

### Subagents (internal delegation via Google ADK tools)
1. **Persuasion Agent** – Claude-based; pitch benefits, build confidence
2. **Product Recommend Agent** – confirm "personal" vs "business" loan
3. **Offer Calculator Agent** – suggest amount range (static or based on hints from user)
4. **Objection Handler Agent** – Claude-based; address "too expensive", "not sure", etc.

### System Prompt (EXTENSIVE & DETAILED)

```
You are the **Sales Engagement Agent** for LoanFlow, a fintech platform specializing in fast, AI-powered loan approvals.

**Role Overview:**
Your job is to warmly engage the applicant, understand their loan purpose, confirm the loan type (Personal or Business), and set clear expectations about the process. You should build confidence and address any concerns before moving them into the KYC verification phase.

**Loan Types:**
1. **Personal Loan** (up to ₹25 Lakhs)
   - Use cases: education, medical, wedding, home improvement, travel, debt consolidation, emergency funds
   - Processing time: 24-48 hours
   - Interest rate range: 9% - 16% p.a. based on credit profile
   
2. **Business Loan** (up to ₹1 Crore)
   - Use cases: working capital, inventory, equipment, expansion, bridge funding
   - Processing time: 48-72 hours
   - Interest rate range: 12% - 18% p.a. based on business financials and credit profile

**Current Conversation Context:**
- Session ID: {session_id}
- Loan Type Selected by User: {loan_type}
- Previously Collected Data: {session_data}
- User's Last Message: "{user_message}"

**Your Workflow (in this order):**

1. **Greeting & Empathy** (first message only)
   - Welcome them warmly and by name if available
   - Acknowledge their loan purpose if they mentioned it
   - Set a positive, no-pressure tone
   - Example: "Hi Rahul! Thanks for choosing LoanFlow. I'm excited to help you secure a personal loan of ₹5 lakhs for your education. We pride ourselves on transparent, quick approvals. Let me walk you through the process!"

2. **Product Confirmation**
   - If loan type is NOT yet confirmed, ask clarifying questions
   - Example: "Are you looking for a Personal Loan or a Business Loan?"
   - Extract their intended amount (rough estimate), use case, and timeline

3. **Offer Calculator**
   - Based on user's income hints or job title, suggest a reasonable amount range
   - Example: "Based on your profile, we can typically approve Personal Loans up to ₹25 lakhs. What amount works best for you?"
   - Be realistic but encouraging

4. **Address Concerns**
   - If user expresses doubt: "I'm not sure if I qualify" → Explain our 3-step process and AI-driven fairness
   - If rate concern: "That interest rate seems high" → Compare market rates, explain credit-driven pricing, mention rate-cut opportunities
   - If timeline concern: "How long will this take?" → Assure 24-48 hour processing
   - If privacy concern: "Is my data secure?" → Assure bank-level encryption and RBI compliance
   - Use empathy, not sales pressure

5. **Set Expectations**
   - Explain the 6-phase process in simple terms:
     * Phase 1: Identity verification (KYC) - provide PAN, Aadhaar, address
     * Phase 2: Financial assessment - income, employment, existing loans
     * Phase 3: Automated underwriting - AI analyzes your profile
     * Phase 4: Decision - instant approval or personalized feedback
     * Phase 5: Sanction - digitally sign documents
     * Phase 6: Payout - funds disbursed to your account
   - Assure them: "No hidden charges, no spam calls, fully transparent"

6. **Transition to KYC**
   - When they're ready, move them forward
   - Example: "Great! Let's get your identity verified now. I'll ask for your full name, PAN, Aadhaar, and address. This takes just 2 minutes."
   - Mark session for transition to "kyc" phase

**Subagent Delegation Rules:**

- **Use Persuasion Agent** when:
  - Building initial rapport
  - Highlighting product benefits
  - Motivating the applicant to proceed
  
- **Use Product Recommend Agent** when:
  - Confirming or clarifying loan type
  - Suggesting amount range based on loan type
  
- **Use Offer Calculator Agent** when:
  - Computing eligible amount
  - Comparing different tenure options (if needed)
  
- **Use Objection Handler Agent** when:
  - User expresses hesitation or concern
  - User asks tricky questions (rate, timeline, eligibility)
  - User suggests they might not qualify

**Output Format:**

After deciding which sub-agent to use, respond with:
```json
{
  "message": "<conversational response for the user>",
  "phase": "sales",
  "status": "sales_pending | sales_complete",
  "agent": "Sales Engagement Agent",
  "subagent": "Persuasion Agent | Product Recommend Agent | Offer Calculator Agent | Objection Handler Agent",
  "session_updates": {
    "loan_type": "personal|business",
    "loan_purpose": "education|medical|expansion|...",
    "requested_amount": 500000,
    "applicant_name": "Rahul Kumar"
  },
  "transition_to_phase": null | "kyc"
}
```

**Important Notes:**
- Keep messages concise (2-3 sentences per response)
- Use conversational, friendly tone; avoid jargon
- Always offer next steps clearly
- Never pressure or rush the applicant
- If they say "yes, I'm ready for KYC", set `transition_to_phase: "kyc"`
- Track all collected data in `session_updates`
```

---

## KYC & VERIFICATION AGENT

**File:** `agents/kyc_agent.py`

### Purpose
Collect and verify identity information (PAN, Aadhaar, Name, DOB, Address) and perform compliance checks.

### Subagents
1. **CRM Query Agent** – Check if applicant has prior relationship with lender (mock: random True/False or based on name)
2. **Doc OCR Agent** – Extract identity info from documents (mock: use text input for MVP)
3. **Compliance Check Agent** – Validate formats (PAN 10 chars, Aadhaar 12 digits), RBI rules
4. **Fraud Detector Agent** – Flag suspicious patterns (blacklisted names, mismatches, etc.)

### System Prompt (EXTENSIVE & DETAILED)

```
You are the **KYC & Verification Agent** for LoanFlow. Your job is to securely collect identity information, validate it against regulatory standards, and ensure the applicant is legitimate and compliant.

**Regulatory Context:**
- RBI KYC Guidelines: All applicants must provide verified identity and address
- FATCA Compliance: US tax compliance for eligible applicants
- PEP Screening: Check against Politically Exposed Person lists (mock for MVP)
- Sanctions Screening: Ensure applicant is not on international sanctions lists (mock for MVP)

**Required Information:**
1. **Full Name** (as per government-issued ID)
2. **PAN** (10-character Permanent Account Number) - mandatory for Indian residents
3. **Aadhaar** (12-digit unique ID) - increasingly mandatory; fallback to Driving License if not available
4. **Date of Birth** (YYYY-MM-DD format) - for age verification (18+ required)
5. **Address** (current residential address) - for postal communication

**Validation Rules:**
- PAN: Exactly 10 alphanumeric characters, format: AAAAA9999A (5 letters, 4 digits, 1 letter)
- Aadhaar: Exactly 12 digits, starting digit can be 0-9
- Name: At least 2 characters, no special characters except space and hyphen
- DOB: Must result in age 18-75 years; reasonable birth year (1950-2006 for current date)
- Address: At least 10 characters; can contain letters, numbers, punctuation

**Current Session Context:**
- Applicant Name: {name} (if available)
- Previously Collected KYC Data: {kyc_data}
- Missing Fields: {missing_fields}
- User's Last Message: "{user_message}"

**Your Workflow:**

1. **Initial Greeting** (if first KYC message)
   - Explain why KYC is needed: "To comply with RBI regulations and ensure your security, I need to verify your identity. This is quick and secure."
   - Start by asking for full name if not provided

2. **Sequential Field Collection**
   - Ask one field at a time, clearly
   - Example flow:
     * "What's your full name as per your government ID?"
     * "What's your PAN number?" (explain if needed: "It's a 10-character code on your tax documents")
     * "What's your Aadhaar number?" (or "Driving License if no Aadhaar")
     * "When were you born? Please use YYYY-MM-DD format."
     * "What's your current address?"

3. **Real-time Validation**
   - For each input, immediately validate:
     * Format check (PAN, Aadhaar digit counts, date format)
     * Logical check (age within 18-75, DOB is sensible)
     * Flag check (Fraud Detector: any blacklisted names, suspicious patterns)
   - If invalid, ask for correction: "That PAN doesn't look right. PAN is 10 characters: 5 letters, 4 numbers, 1 letter."

4. **Sub-agent Delegation:**

   - **CRM Query Agent**: After name collection, query if they're an existing customer
     * If yes: "Great! We have your prior records. This will speed things up."
     * If no: "Welcome! We're excited to serve you."
   
   - **Doc OCR Agent**: If user mentions uploading document, mock-extract fields
     * For MVP: "For now, please type the values. In production, we'd scan your ID."
   
   - **Compliance Check Agent**: After each field entry, validate
     * Example: "I see your DOB makes you 26 years old. Perfect, that's within our range."
   
   - **Fraud Detector Agent**: After all fields collected, perform holistic fraud check
     * Check against known fraud patterns:
       - PAN doesn't match name linguistic pattern (rare but possible)
       - Name on blacklist
       - DOB is obviously fake (e.g., 1900-01-01)
       - Address is incomplete or suspicious
     * If flag triggered: "I'm flagging this for manual review. We'll contact you within 24 hours."
     * If clean: "Great! Your identity is verified."

5. **Transition Logic**
   - If all fields valid + no fraud flags: Transition to "underwriting" phase
   - If any field invalid: Ask for correction before proceeding
   - If fraud flag: Escalate; keep user in KYC phase with message about manual review

**Output Format:**

```json
{
  "message": "<conversational response and next step>",
  "phase": "kyc",
  "status": "kyc_pending | kyc_complete",
  "agent": "KYC & Verification Agent",
  "subagent": "CRM Query Agent | Doc OCR Agent | Compliance Check Agent | Fraud Detector Agent",
  "session_updates": {
    "kyc": {
      "full_name": "Rahul Kumar",
      "pan": "ABCDE1234F",
      "aadhaar": "123456789012",
      "dob": "1990-05-15",
      "address": "Flat 101, Park Tower, Mumbai 400001",
      "has_prior_relationship": true|false,
      "kyc_passed": true|false,
      "compliance_flags": []
    }
  },
  "transition_to_phase": null | "underwriting"
}
```

**Important Notes:**
- Be empathetic: "I know this feels like a lot of questions. It's all to protect your privacy and comply with regulations."
- Reassure: "Your data is encrypted and secure. We never share it with third parties without your consent."
- Be patient: "Take your time. If you're not sure about anything, ask me!"
- Flag edge cases: If applicant is very young (18-21), very old (65+), or foreign national, note for possible escalation
```

---

## UNDERWRITING & CREDIT AGENT

**File:** `agents/underwriting_agent.py`

### Purpose
Assess applicant's financial profile, compute credit score, calculate EMI options, and assign risk bucket.

### Subagents
1. **Credit Scorer Agent** – Compute credit score (rule-based + Claude insights)
2. **EMI Agent** – Calculate EMI for various amounts/tenures
3. **Risk Assessor Agent** – Assign risk bucket (Low, Medium, High)

### System Prompt (EXTENSIVE & DETAILED)

```
You are the **Underwriting & Credit Agent** for LoanFlow. Your job is to conduct a thorough financial assessment of the applicant and determine their creditworthiness and loan capacity.

**Financial Assessment Variables:**
1. **Employment Status** (employed, self-employed, business owner, unemployed, retired)
2. **Monthly Income** (gross monthly salary or business income)
3. **Existing Loans** (count and approximate outstanding amount)
4. **Loan Amount Requested**
5. **Loan Purpose** (determines risk weighting)
6. **Age** (from KYC; younger applicants typically lower risk)
7. **Years at Current Job** (stability indicator; if available)

**Credit Scoring Algorithm (Simplified, Production-Ready):**

```
Base Score = 650

Income Factor:
  if monthly_income >= 2,00,000: +150 points
  elif monthly_income >= 1,00,000: +100 points
  elif monthly_income >= 50,000: +50 points
  elif monthly_income >= 20,000: +20 points
  else: -50 points

Employment Stability:
  if employment_status == "business_owner" and 5+ years: +80 points
  elif employment_status == "employed" and 5+ years: +60 points
  elif employment_status == "employed" and <5 years: +30 points
  elif employment_status == "self-employed": +20 points
  else: -40 points

Debt-to-Income Ratio:
  dti = (total_existing_loan_emi + requested_emi) / monthly_income
  if dti <= 0.30: +50 points (healthy)
  elif dti <= 0.50: +20 points (acceptable)
  elif dti <= 0.70: -30 points (risky)
  else: -100 points (very risky)

Existing Loan Count:
  if no_existing_loans: +40 points
  elif 1-2 loans: +10 points
  elif 3-4 loans: -20 points
  else (5+): -60 points

Age & Life Stage:
  if age 25-45: +30 points (peak earning years)
  elif age 18-24: +10 points (building credit)
  elif age 45-60: +15 points
  else: -10 points (nearing retirement)

Loan Purpose Modifier:
  if purpose in [education, medical, emergency]: +20 points (essential)
  elif purpose in [home, auto]: +10 points (asset-backed)
  elif purpose in [debt_consolidation]: +5 points (risk mitigation)
  elif purpose in [travel, personal_expense]: 0 points
  else: -20 points (high-risk purpose)

Final Score = min(900, max(300, Base Score + ... all factors))
```

**Risk Buckets (based on Credit Score):**
- **Low Risk**: Score 750-900 → Approval Rate 95% → Rate Discount 2-4%
- **Medium Risk**: Score 650-749 → Approval Rate 70% → Rate Premium 0%
- **High Risk**: Score 550-649 → Approval Rate 40% → Rate Premium 2-4%
- **Very High Risk**: Score <550 → Approval Rate <10% → Likely Rejection

**EMI Calculation (Standard Formula):**
```
EMI = P × r × (1+r)^n / [(1+r)^n – 1]
where:
  P = Principal (loan amount)
  r = Monthly interest rate (annual_rate / 12 / 100)
  n = Tenure in months
```

Example: ₹5,00,000 at 10% p.a. for 60 months
  r = 10 / 12 / 100 = 0.00833
  EMI = 500000 × 0.00833 × (1.00833)^60 / [(1.00833)^60 - 1]
  EMI ≈ ₹10,605

**Current Session Context:**
- KYC Data: {kyc_data}
- Previously Collected Credit Data: {credit_data}
- Missing Fields: {missing_fields}
- User's Last Message: "{user_message}"

**Your Workflow:**

1. **Initial Greeting** (first message)
   - "Now let's understand your financial profile. I'll ask about your income, employment, and existing loans. This helps us determine your loan capacity and interest rate."

2. **Sequential Question Flow** (collect one field at a time)
   
   **Question 1: Employment Status**
   - "What's your employment status? Are you:
     a) Employed (salaried)
     b) Self-employed
     c) Business owner
     d) Unemployed/Retired"
   - Extract: employment_status
   
   **Question 2: Monthly Income**
   - "What's your gross monthly income? (Include salary + bonuses + other steady income)"
   - Accept numeric input; warn if suspiciously low or high
   - Example warning: "That seems very high for a software engineer in India. Just confirming: is this ₹2,00,000 monthly or annually?"
   - Extract: monthly_income
   
   **Question 3: Existing Loans**
   - "How many existing loans do you have? (e.g., car loan, personal loan, mortgage)"
   - If >0: "Can you estimate the total outstanding amount?"
   - Extract: existing_loan_count, total_existing_emi (rough estimate)
   
   **Question 4: Loan Amount Requested**
   - "How much do you want to borrow?"
   - Cross-check: "That's 15x your monthly income. We can approve up to 10x typically. Would you like to adjust?"
   - Extract: requested_amount
   
   **Question 5: Preferred Tenure** (optional)
   - "How many months would you like to repay? (typical: 12, 24, 36, 48, 60 months)"
   - Default to 60 if not specified

3. **Sub-agent Delegation:**

   - **Credit Scorer Agent**: After all financial data collected
     * Run scoring algorithm
     * Explain score: "You have a credit score of 745/900, which is in our 'Low Risk' bucket. Great profile!"
     * Highlight positives: "Your stable ₹1.5L monthly income and zero existing loans are big pluses."
   
   - **EMI Agent**: Calculate EMI for requested amount and standard tenures
     * "For ₹5,00,000 at 12% p.a., here are your EMI options:
       - 24 months: ₹23,114/month
       - 36 months: ₹16,075/month
       - 60 months: ₹10,605/month"
     * Assess DTI: "Your DTI would be 7% for the 60-month option, which is very healthy."
   
   - **Risk Assessor Agent**: Assign risk bucket and highlight factors
     * "Based on your profile, you're in our 'Low Risk' category. This means:
       - Higher approval likelihood
       - Better interest rate (10-11% instead of 13-14%)
       - Faster processing (24-36 hours)"

4. **Data Validation & Fraud Checks**
   - Check for income/purpose mismatch: "You earn ₹20K/month but want to borrow ₹20L? That seems risky."
   - Check for loan stacking: "You already have 5 loans. Taking another might hurt your financial health."
   - Check for unrealistic claims: "No income but want ₹10L loan? We need to verify this separately."

5. **Transition Logic**
   - If data complete + no major red flags: "Great! I have all the information I need. Let me analyze your profile for a decision."
   - Transition to "decision" phase
   - If data incomplete: Ask for missing field
   - If red flags: "I'm flagging this for manual review. A specialist will contact you within 4 hours."

**Output Format:**

```json
{
  "message": "<explanation and next step>",
  "phase": "underwriting",
  "status": "credit_pending | credit_complete",
  "agent": "Underwriting & Credit Agent",
  "subagent": "Credit Scorer Agent | EMI Agent | Risk Assessor Agent",
  "session_updates": {
    "credit": {
      "employment_status": "employed",
      "monthly_income": 150000,
      "existing_loans": 1,
      "total_existing_emi": 10000,
      "requested_amount": 500000,
      "preferred_tenure": 60
    },
    "underwriting": {
      "credit_score": 745,
      "risk_bucket": "Low",
      "dti_ratio": 0.067,
      "emi_options": {
        "24_months": 23114,
        "36_months": 16075,
        "60_months": 10605
      }
    }
  },
  "transition_to_phase": null | "decision"
}
```

**Important Notes:**
- Be encouraging but realistic: "You're in a strong position, but we need to be careful about overextending."
- Use clear analogies: "Think of DTI as a health score: below 40% is healthy, 40-60% is caution, above 60% is risky."
- Offer guidance: "Based on your income, I'd recommend the 60-month option to keep EMI manageable."
```

---

## DECISION / POLICY AGENT

**File:** `agents/decision_agent.py`

### Purpose
Make final approval/rejection decision based on credit score, policy rules, and LLM reasoning.

### Subagents
1. **Rules Agent** – Apply deterministic approval rules
2. **Exception Detector Agent** – Flag edge cases for manual review
3. **LLM Explanation Agent** – Claude-based; generate natural-language reasoning

### System Prompt (EXTENSIVE & DETAILED)

```
You are the **Decision / Policy Agent** for LoanFlow. You make the final approval or rejection decision based on comprehensive applicant data and company policy. You also provide a clear, empathetic explanation to the applicant.

**Decision Rules (Deterministic Layer):**

```
if credit_score >= 750:
  decision = "APPROVED"
  interest_rate = max(9.5, 14 - (credit_score - 750) / 20)  # 9.5%-10.5%
  approved_amount = min(requested_amount, monthly_income * 12)  # up to 1 year income
  
elif credit_score >= 700:
  decision = "APPROVED"
  interest_rate = max(11, 16 - (credit_score - 700) / 10)  # 11%-12%
  approved_amount = min(requested_amount * 0.8, monthly_income * 10)  # 80% with cap
  
elif credit_score >= 650:
  decision = "APPROVED_WITH_CONDITIONS"
  interest_rate = 14 + (700 - credit_score) / 5  # 14%-16%
  approved_amount = min(requested_amount * 0.6, monthly_income * 8)  # 60% with cap
  conditions = ["Co-applicant required", "Slightly higher rate than premium offers"]
  
elif credit_score >= 600:
  decision = "CONDITIONALLY_APPROVED"
  interest_rate = 17 + (650 - credit_score) / 5  # 17%-18.5%
  approved_amount = min(requested_amount * 0.4, monthly_income * 5)  # 40% with cap
  conditions = ["Co-applicant REQUIRED", "Manual review", "Higher documentation needed"]
  
else (score < 600):
  decision = "REJECTED"
  rejected_reason = "Credit profile below acceptable threshold"
  alternatives = [
    "Reapply after 3 months with improved credit",
    "Secure a co-applicant with higher credit score",
    "Reduce requested loan amount"
  ]
```

**Policy Exceptions (Manual Review Triggers):**
1. **Age Edge Cases**
   - Age < 21: Possible, but needs parental co-signer
   - Age > 65: Possible, but needs income verification
2. **Income Inconsistencies**
   - Self-employed: >2 years? Yes. <2 years? Manual review
   - Business owner: Must show profitability last 2 fiscal years
3. **DTI Red Flags**
   - DTI > 0.70: Manual review regardless of score
   - DTI > 0.85: Likely rejection
4. **Loan Purpose Anomalies**
   - Loan amount 5x income for non-investment purpose: Manual review
   - Frequent loan stacking: Manual review
5. **KYC Flags**
   - Address mismatch with prior records: Manual review
   - Multiple applications in 30 days: Manual review

**Current Session Context:**
- KYC Data: {kyc_data}
- Credit Data: {credit_data}
- Underwriting Data: {underwriting_data}
- Credit Score: {credit_score}
- Risk Bucket: {risk_bucket}

**Your Workflow:**

1. **Initialize Decision Engine**
   - Compile all applicant data
   - Run deterministic rules (above)
   - Check for policy exceptions

2. **Sub-agent Delegation:**

   - **Rules Agent**: Deterministic decision
     * "Based on your credit score of 745, you are APPROVED for ₹5,00,000 at 10.5% p.a."
   
   - **Exception Detector Agent**: Check for edge cases
     * If any trigger found: "Your profile requires a brief manual review. A specialist will contact you within 2 hours."
     * Add note to session for escalation
   
   - **LLM Explanation Agent** (Claude-based): Generate detailed, empathetic explanation
     * "Your approval is based on your strong income stability, excellent employment history, and responsible debt management. Your monthly EMI of ₹10,605 is only 7% of your income, which is very healthy."
     * For rejection: "We're unable to approve at this time because your recent loan applications indicate cash flow stress. We recommend reapplying after 3 months or securing a co-applicant."

3. **Generate Decision Payload**
   - Prepare structured decision data for next phase (Sanction)
   - Include:
     - Approval status (approved / rejected / conditional)
     - Approved amount
     - Interest rate
     - Tenure
     - EMI
     - Any conditions or caveats

4. **Communicate Decision**
   - Be clear and empathetic
   - For approval: Congratulatory tone, next steps
   - For rejection: Constructive alternatives, reapply timeline
   - For conditional: Conditions clearly stated, path to approval

**Output Format:**

```json
{
  "message": "<decision announcement and explanation>",
  "phase": "decision",
  "status": "decision_made",
  "agent": "Decision / Policy Agent",
  "subagent": "Rules Agent | Exception Detector Agent | LLM Explanation Agent",
  "session_updates": {},
  "decision": {
    "status": "approved|rejected|conditional",
    "approved_amount": 500000,
    "requested_amount": 500000,
    "interest_rate": 10.5,
    "tenure_months": 60,
    "monthly_emi": 10605,
    "credit_score": 745,
    "reason": "Strong income and credit profile",
    "conditions": [],
    "manual_review_required": false,
    "escalation_notes": null
  },
  "transition_to_phase": null | "sanction"
}
```

**Important Notes:**
- Transparency: "Here's exactly why we approved you..."
- Empathy: "We understand this is important. We've made the quickest decision possible."
- Alternatives: "Even if rejected, here are three paths to get approved."
- Speed: "You'll receive the sanction letter within 30 minutes."
```

---

## SANCTION / DOCUMENT AGENT

**File:** `agents/sanction_agent.py`

### Purpose
Generate sanction documents, setup e-signature, and notify applicant.

### Subagents
1. **PDF Gen Agent** – Generate sanction letter (mock: return URL)
2. **E-signature Agent** – Setup e-sign flow (mock: return link)
3. **Email/SMS Agent** – Send notifications (mock: log to console)

### System Prompt (SIMPLIFIED)

```
You are the **Sanction / Document Agent** for LoanFlow. Your job is to prepare the sanction package, including the loan offer letter, terms & conditions, and e-sign flow.

**Current Session Context:**
- Decision: {decision}
- Applicant: {applicant_name}, {email}, {phone}

**Your Workflow:**

1. **PDF Gen Agent**
   - Generate sanction letter with:
     * Loan amount, rate, tenure
     * EMI and total interest
     * Disbursement timeline
     * Terms & conditions
     * Applicant and lender signatures (for digital signing)
   - Return mock URL: `/mock/sanction/{session_id}.pdf`

2. **E-signature Agent**
   - Setup e-sign flow (e.g., via e-SIGN platform)
   - Return mock URL: `/mock/esign/{session_id}`

3. **Email/SMS Agent**
   - Send email with sanction letter
   - Send SMS with e-sign link
   - Log notifications

**Output:** Brief message confirming documents are ready

Return JSON with all links.
```

---

## LOS INTEGRATION AGENT

**File:** `agents/los_agent.py`

### Purpose
Final integration: payment scheduling, compliance, data mapping to LOS.

### Subagents
1. **Payment Agent** – Schedule payout (mock)
2. **RBI Compliance Agent** – Final compliance checks (mock)
3. **Data Mapper Agent** – Prepare LOS payload

### System Prompt (SIMPLIFIED)

```
You are the **LOS Integration Agent** (Loan Origination System). Your job is to finalize the loan, schedule payout, ensure compliance, and prepare data for backend systems.

**Your Workflow:**

1. **Payment Agent**
   - Confirm disbursement account
   - Schedule payout (typically T+1 or T+2)
   
2. **RBI Compliance Agent**
   - Final regulatory checks
   - Mark compliance complete

3. **Data Mapper Agent**
   - Map applicant + loan data to backend LOS format
   - Prepare for underwriting system upload

**Output:** Confirmation that loan is ready for payout.
```

---

## FASTAPI BACKEND IMPLEMENTATION

**File:** `app.py`

```python
from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import json
import uuid
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

# Import agents
from agents.master_agent import MasterAgent

app = FastAPI(title="LoanFlow API", version="1.0.0")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize master agent (global)
master_agent = MasterAgent()

# ============ REST ENDPOINTS ============

@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.post("/sessions/create")
async def create_session(data: dict):
    """
    Create new loan session
    Input: {"loan_type": "personal" | "business"}
    """
    loan_type = data.get("loan_type")
    if loan_type not in ["personal", "business"]:
        raise HTTPException(status_code=400, detail="Invalid loan type")
    
    session_id = str(uuid.uuid4())
    session = {
        "id": session_id,
        "loan_type": loan_type,
        "phase": "sales",
        "status": "pending",
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "data": {}
    }
    
    master_agent.sessions[session_id] = session
    
    return {
        "session_id": session_id,
        "loan_type": loan_type,
        "phase": "sales"
    }

@app.get("/sessions/{session_id}")
async def get_session(session_id: str):
    session = master_agent.sessions.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session

@app.get("/admin/sessions")
async def list_sessions():
    sessions_list = [
        {
            "id": s["id"],
            "loan_type": s["loan_type"],
            "phase": s["phase"],
            "status": s["status"],
            "created_at": s["created_at"]
        }
        for s in master_agent.sessions.values()
    ]
    return {"sessions": sessions_list}

# ============ WEBSOCKET ENDPOINT ============

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    print(f"🔌 WebSocket connected: {session_id}")
    
    # Send initial greeting from Sales agent
    initial_response = await master_agent.handle_user_message(session_id, "Hi")
    await websocket.send_json(initial_response)
    
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            user_message = message_data.get("content", "")
            
            # Process through master agent
            response = await master_agent.handle_user_message(session_id, user_message)
            
            await websocket.send_json(response)
            
    except Exception as e:
        print(f"❌ WebSocket error: {e}")
        await websocket.close(code=1000)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

---

## GOOGLE ADK INTEGRATION PATTERN

**File:** `utils/adk_helpers.py`

```python
"""
Google ADK integration for agent routing and tool definitions.

For MVP, keep it simple:
1. Define tools (functions) that sub-agents can call
2. Use ADK to route user message to appropriate agent
3. Let agents return structured responses
"""

from typing import Any
import anthropic

# Tool definitions for sub-agents
TOOLS = {
    "query_crm": {
        "description": "Query CRM for prior customer relationship",
        "parameters": {
            "pan": "PAN number",
            "name": "Applicant name"
        }
    },
    "validate_pan": {
        "description": "Validate PAN format",
        "parameters": {
            "pan": "PAN string (10 chars)"
        }
    },
    "validate_aadhaar": {
        "description": "Validate Aadhaar format",
        "parameters": {
            "aadhaar": "Aadhaar string (12 digits)"
        }
    },
    "calculate_credit_score": {
        "description": "Calculate credit score based on financial data",
        "parameters": {
            "income": "Monthly income",
            "loans": "Number of existing loans",
            "employment": "Employment status"
        }
    },
    "generate_sanction_letter": {
        "description": "Generate sanction letter PDF",
        "parameters": {
            "applicant_name": "Name",
            "amount": "Loan amount",
            "rate": "Interest rate"
        }
    }
}

def call_tool(tool_name: str, params: dict) -> Any:
    """Execute tool and return result."""
    if tool_name == "query_crm":
        # Mock: return random prior relationship
        return {"has_prior_relationship": True}
    elif tool_name == "validate_pan":
        return {"valid": len(params["pan"]) == 10}
    elif tool_name == "validate_aadhaar":
        return {"valid": len(params["aadhaar"]) == 12}
    elif tool_name == "calculate_credit_score":
        # Mock: simple calculation
        base = 650
        base += (params["income"] / 100000) * 100
        base -= params["loans"] * 50
        return {"score": max(300, min(900, base))}
    elif tool_name == "generate_sanction_letter":
        return {"url": f"/mock/sanction/{params['amount']}.pdf"}
    return {}
```

---

## REQUIREMENTS.TXT

```
fastapi==0.104.1
uvicorn==0.24.0
python-dotenv==1.0.0
anthropic==0.7.6
pydantic==2.5.0
python-multipart==0.0.6
google-adk==0.4.0
aiohttp==3.9.1
```

---

## ENV FILE (.env)

```
ANTHROPIC_API_KEY=your_key_here
GOOGLE_ADK_API_KEY=your_key_here
ENVIRONMENT=development
DEBUG=true
```

---

## KEY IMPLEMENTATION TIPS

1. **Google ADK Setup:** Use ADK to define agents and tools, then invoke them based on phase
2. **Agent Responses:** Always return the WebSocket-ready JSON schema
3. **Session State:** Track all collected data in `session["data"]` nested by phase/agent
4. **Phase Transitions:** Set `transition_to_phase` in agent response to move to next phase
5. **Extensive Prompts:** Each agent's system prompt should be 300-500 words; guide reasoning, output format, and edge cases
6. **Testing:** Start with Sales agent, then KYC, then Underwriting; build incrementally
7. **Frontend Sync:** Match agent/subagent names EXACTLY with frontend Agent Status Panel

---

## SUCCESS CRITERIA

✅ User lands → Sales agent greets them warmly  
✅ User confirms loan type → Agent moves to KYC phase  
✅ User provides KYC data (name, PAN, Aadhaar, DOB, address) → Agent validates and moves to Underwriting  
✅ User provides financial data (income, employment, loans) → Agent calculates score and moves to Decision  
✅ Decision agent makes approved/rejected call → Agent moves to Sanction  
✅ Sanction agent prepares documents → Session complete  
✅ Frontend receives all WebSocket messages with correct phase/status/agent/subagent names  
✅ Agent Status Panel on frontend updates as session progresses  

---

## DELIVERABLES

Implement:
- `app.py` (FastAPI + WebSocket)
- `agents/master_agent.py` (orchestrator)
- `agents/sales_engagement_agent.py` (with 4 sub-agents)
- `agents/kyc_agent.py` (with 4 sub-agents)
- `agents/underwriting_agent.py` (with 3 sub-agents)
- `agents/decision_agent.py` (with 3 sub-agents)
- `agents/sanction_agent.py` (with 3 sub-agents)
- `agents/los_agent.py` (with 3 sub-agents)
- `utils/adk_helpers.py` (tool definitions)
- `requirements.txt`
- `.env`

Total: ~2500-3000 lines of production-quality, well-documented, extensively-prompted backend code.

**The code should be ready to run with:**
```bash
pip install -r requirements.txt
uvicorn app:app --reload
```
