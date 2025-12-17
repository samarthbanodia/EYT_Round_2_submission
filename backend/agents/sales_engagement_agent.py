"""
Sales Engagement Agent

Purpose:
Warm up the applicant, confirm loan type, provide product guidance, and address any concerns before moving to KYC.

Subagents (internal delegation):
1. Persuasion Agent – Claude-based; pitch benefits, build confidence
2. Product Recommend Agent – confirm "personal" vs "business" loan
3. Offer Calculator Agent – suggest amount range (static or based on hints from user)
4. Objection Handler Agent – Claude-based; address "too expensive", "not sure", etc.
"""

import os
from typing import Dict, Any
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()


class SalesEngagementAgent:
    """
    Sales Engagement Agent for LoanFlow.
    Handles initial user interaction, loan type confirmation, and expectation setting.
    """

    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = "gpt-4-turbo-preview"

    def get_system_prompt(self, session: Dict[str, Any], loan_type: str) -> str:
        """Generate comprehensive system prompt for Sales agent."""

        loan_type_info = {
            "personal": {
                "max_amount": "₹25 Lakhs",
                "use_cases": "education, medical, wedding, home improvement, travel, debt consolidation, emergency funds",
                "processing_time": "24-48 hours",
                "rate_range": "9% - 16% p.a."
            },
            "business": {
                "max_amount": "₹1 Crore",
                "use_cases": "working capital, inventory, equipment, expansion, bridge funding",
                "processing_time": "48-72 hours",
                "rate_range": "12% - 18% p.a."
            }
        }

        info = loan_type_info.get(loan_type, loan_type_info["personal"])

        return f"""You are the **Sales Engagement Agent** for LoanFlow, a fintech platform specializing in fast, AI-powered loan approvals.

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

**Current Loan Type:** {loan_type.upper() if loan_type else "Not selected yet"}
**Max Amount:** {info['max_amount']}
**Use Cases:** {info['use_cases']}
**Processing Time:** {info['processing_time']}
**Rate Range:** {info['rate_range']}

**Previously Collected Data:**
{self._format_session_data(session)}

**Your Workflow (in this order):**

1. **Greeting & Empathy** (first message only)
   - Welcome them warmly and by name if available
   - Acknowledge their loan purpose if they mentioned it
   - Set a positive, no-pressure tone
   - Example: "Hi! Thanks for choosing LoanFlow. I'm excited to help you secure a loan. We pride ourselves on transparent, quick approvals. Let me walk you through the process!"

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
   - If rate concern: "That interest rate seems high" → Compare market rates, explain credit-driven pricing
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
   - Signal readiness to transition to "kyc" phase

**Important Guidelines:**
- Keep messages concise (2-4 sentences per response)
- Use conversational, friendly tone; avoid jargon
- Always offer next steps clearly
- Never pressure or rush the applicant
- Track all collected data for session updates
- If they say "yes, I'm ready for KYC" or similar, indicate phase transition

**Output Instructions:**
Respond naturally and conversationally. At the end of your response, if the user has indicated they're ready to move forward, say: "[TRANSITION_TO_KYC]"
Also indicate which subagent you're using by starting your response with one of: [PERSUASION], [PRODUCT_RECOMMEND], [OFFER_CALCULATOR], or [OBJECTION_HANDLER]
"""

    def _format_session_data(self, session: Dict[str, Any]) -> str:
        """Format session data for prompt."""
        data = session.get("data", {})
        if not data:
            return "None collected yet"

        formatted = []
        for key, value in data.items():
            if isinstance(value, dict):
                formatted.append(f"{key}: {value}")
            else:
                formatted.append(f"{key}: {value}")

        return "\n".join(formatted) if formatted else "None collected yet"

    def _determine_subagent(self, response_text: str) -> str:
        """Determine which subagent was used based on response markers."""
        if "[PERSUASION]" in response_text:
            return "Persuasion Agent"
        elif "[PRODUCT_RECOMMEND]" in response_text:
            return "Product Recommend Agent"
        elif "[OFFER_CALCULATOR]" in response_text:
            return "Offer Calculator Agent"
        elif "[OBJECTION_HANDLER]" in response_text:
            return "Objection Handler Agent"
        else:
            return "Persuasion Agent"  # Default

    def _extract_session_updates(self, user_message: str, response_text: str, session: Dict[str, Any]) -> Dict[str, Any]:
        """Extract session updates from conversation."""
        updates = {}

        # Extract loan type if mentioned
        user_lower = user_message.lower()
        if "business" in user_lower and "loan" in user_lower:
            updates["loan_type"] = "business"
        elif "personal" in user_lower and "loan" in user_lower:
            updates["loan_type"] = "personal"

        # Extract rough amount if mentioned
        import re
        amount_patterns = [
            r'₹\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:lakh|lac|cr|crore)?',
            r'(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:lakh|lac|cr|crore)',
            r'(\d+(?:,\d+)*)\s*rupees?'
        ]

        for pattern in amount_patterns:
            match = re.search(pattern, user_lower)
            if match:
                amount_str = match.group(1).replace(',', '')
                try:
                    amount = float(amount_str)
                    # Convert lakhs/crores to rupees
                    if 'lakh' in user_lower or 'lac' in user_lower:
                        amount *= 100000
                    elif 'cr' in user_lower or 'crore' in user_lower:
                        amount *= 10000000
                    updates["requested_amount"] = int(amount)
                except ValueError:
                    pass
                break

        # Extract loan purpose if mentioned
        purposes = {
            "education": ["education", "study", "course", "college", "university"],
            "medical": ["medical", "health", "hospital", "surgery", "treatment"],
            "wedding": ["wedding", "marriage", "shaadi"],
            "home": ["home", "house", "property", "renovation"],
            "business": ["business", "startup", "expand", "inventory", "equipment"],
            "travel": ["travel", "trip", "vacation"],
            "emergency": ["emergency", "urgent", "crisis"]
        }

        for purpose, keywords in purposes.items():
            if any(keyword in user_lower for keyword in keywords):
                updates["loan_purpose"] = purpose
                break

        # Extract name if introduced
        name_patterns = [
            r"(?:my name is|i'm|i am|this is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)",
            r"^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(?:here|speaking)"
        ]

        for pattern in name_patterns:
            match = re.search(pattern, user_message)
            if match:
                updates["applicant_name"] = match.group(1)
                break

        return updates

    async def run(self, session: Dict[str, Any], user_message: str) -> Dict[str, Any]:
        """
        Run the Sales Engagement Agent.

        Args:
            session: Current session data
            user_message: User's message

        Returns:
            Agent response with message, status, and phase information
        """
        loan_type = session.get("data", {}).get("loan_type", "personal")

        # Build conversation history for context
        history = []
        for msg in session.get("history", [])[-6:]:  # Last 3 exchanges
            if msg["role"] == "user":
                history.append({
                    "role": "user",
                    "content": msg["content"]
                })
            elif msg["role"] == "agent":
                history.append({
                    "role": "assistant",
                    "content": msg["content"]
                })

        # Add current user message
        history.append({
            "role": "user",
            "content": user_message
        })

        # Call OpenAI API
        try:
            # Add system message to the beginning of messages
            messages = [
                {"role": "system", "content": self.get_system_prompt(session, loan_type)}
            ] + history

            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=1024,
                messages=messages
            )

            response_text = response.choices[0].message.content

            # Determine subagent used
            subagent = self._determine_subagent(response_text)

            # Clean up response text (remove markers)
            clean_text = response_text.replace("[PERSUASION]", "").replace("[PRODUCT_RECOMMEND]", "").replace(
                "[OFFER_CALCULATOR]", "").replace("[OBJECTION_HANDLER]", "").replace("[TRANSITION_TO_KYC]", "").strip()

            # Check if ready to transition
            transition_to_phase = None
            if "[TRANSITION_TO_KYC]" in response_text or \
               any(phrase in user_message.lower() for phrase in ["yes", "ready", "let's go", "proceed", "sure", "ok"]) and \
               any(phrase in user_message.lower() for phrase in ["kyc", "verify", "next", "continue"]):
                transition_to_phase = "kyc"

            # Extract session updates
            session_updates = self._extract_session_updates(user_message, response_text, session)

            # Determine status
            status = "sales_complete" if transition_to_phase else "sales_pending"

            return {
                "message": clean_text,
                "phase": "sales",
                "status": status,
                "agent": "Sales Engagement Agent",
                "subagent": subagent,
                "session_updates": session_updates,
                "transition_to_phase": transition_to_phase
            }

        except Exception as e:
            print(f"❌ Error in Sales Agent: {e}")
            import traceback
            traceback.print_exc()

            return {
                "message": "I apologize, but I'm having trouble processing your request. Could you please try again?",
                "phase": "sales",
                "status": "sales_pending",
                "agent": "Sales Engagement Agent",
                "subagent": "Error Handler",
                "session_updates": {},
                "transition_to_phase": None
            }
