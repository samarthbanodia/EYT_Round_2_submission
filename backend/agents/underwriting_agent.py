"""
Underwriting & Credit Agent

Purpose:
Assess applicant's financial profile, compute credit score, calculate EMI options, and assign risk bucket.

Subagents:
1. Credit Scorer Agent – Compute credit score (rule-based + Claude insights)
2. EMI Agent – Calculate EMI for various amounts/tenures
3. Risk Assessor Agent – Assign risk bucket (Low, Medium, High)
"""

import os
from typing import Dict, Any
from openai import OpenAI
from dotenv import load_dotenv
import re

from ..utils.adk_helpers import call_tool, calculate_dti_ratio

load_dotenv()


class UnderwritingCreditAgent:
    """
    Underwriting & Credit Agent for LoanFlow.
    Handles financial assessment and creditworthiness determination.
    """

    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = "gpt-4-turbo-preview"

        # Track required fields
        self.required_fields = ["employment_status", "monthly_income", "existing_loans", "requested_amount"]

    def get_system_prompt(self, session: Dict[str, Any]) -> str:
        """Generate comprehensive system prompt for Underwriting agent."""

        credit_data = session.get("data", {}).get("credit", {})
        kyc_data = session.get("data", {}).get("kyc", {})
        missing_fields = [field for field in self.required_fields if not credit_data.get(field)]

        return f"""You are the **Underwriting & Credit Agent** for LoanFlow. Your job is to conduct a thorough financial assessment of the applicant and determine their creditworthiness and loan capacity.

**Applicant KYC Information:**
- Name: {kyc_data.get('full_name', 'Unknown')}
- Age: {kyc_data.get('age', 'Unknown')}
- PAN: {kyc_data.get('pan', 'Not provided')}

**Financial Assessment Variables:**
1. **Employment Status** (employed, self-employed, business_owner, unemployed, retired)
2. **Monthly Income** (gross monthly salary or business income)
3. **Existing Loans** (count and approximate outstanding amount)
4. **Loan Amount Requested**
5. **Preferred Tenure** (optional, default to 60 months)

**Currently Collected Credit Data:**
{self._format_credit_data(credit_data)}

**Missing Fields:** {', '.join(missing_fields) if missing_fields else 'None - all fields collected'}

**Your Workflow:**

1. **Initial Greeting** (first message in underwriting phase)
   - "Now let's understand your financial profile. I'll ask about your income, employment, and existing loans. This helps us determine your loan capacity and interest rate."

2. **Sequential Question Flow** (collect one field at a time)

   **Question 1: Employment Status**
   - "What's your employment status? Are you:
     a) Employed (salaried)
     b) Self-employed
     c) Business owner
     d) Unemployed/Retired"

   **Question 2: Monthly Income**
   - "What's your gross monthly income? (Include salary + bonuses + other steady income)"
   - Warn if suspiciously low or high
   - Example warning: "That seems very high for most professionals. Just confirming: is this ₹2,00,000 monthly?"

   **Question 3: Existing Loans**
   - "How many existing loans do you have? (e.g., car loan, personal loan, mortgage)"
   - If >0: "Can you estimate the total monthly EMI you're currently paying?"

   **Question 4: Loan Amount Requested**
   - "How much would you like to borrow?"
   - Cross-check: "That's quite high relative to your income. We can typically approve up to 10-12x monthly income."

   **Question 5: Preferred Tenure** (optional)
   - "How many months would you like to repay? (typical: 12, 24, 36, 48, 60 months)"

3. **Subagent Usage:**
   - Use [CREDIT_SCORER] when computing credit score after financial data collected
   - Use [EMI_AGENT] when calculating EMI options
   - Use [RISK_ASSESSOR] when assigning risk bucket based on score and DTI

4. **Data Validation & Insights**
   - Check for income/purpose mismatch
   - Check for loan stacking
   - Check for unrealistic claims
   - Provide constructive feedback

5. **Credit Analysis** (after all data collected)
   - Calculate credit score
   - Calculate EMI options (24, 36, 60 months)
   - Assess DTI (Debt-to-Income ratio)
   - Assign risk bucket
   - Explain findings clearly

6. **Transition Logic**
   - If data complete + no major red flags: "Great! I have all the information I need. Let me analyze your profile for a decision."
   - Say "[TRANSITION_TO_DECISION]"
   - If data incomplete: Ask for missing field
   - If red flags: "I'm flagging this for manual review."

**Important Guidelines:**
- Be encouraging but realistic
- Use clear analogies: "Think of DTI as a health score: below 40% is healthy, 40-60% is caution, above 60% is risky."
- Offer guidance: "Based on your income, I'd recommend the 60-month option to keep EMI manageable."
- One field at a time

**Output Instructions:**
Respond naturally and conversationally. Start your response with the subagent marker: [CREDIT_SCORER], [EMI_AGENT], or [RISK_ASSESSOR].
If ready to transition, end with: [TRANSITION_TO_DECISION]
"""

    def _format_credit_data(self, credit_data: Dict[str, Any]) -> str:
        """Format credit data for prompt."""
        if not credit_data:
            return "None collected yet"

        formatted = []
        for key, value in credit_data.items():
            formatted.append(f"- {key}: {value}")

        return "\n".join(formatted) if formatted else "None collected yet"

    def _determine_subagent(self, response_text: str) -> str:
        """Determine which subagent was used based on response markers."""
        if "[CREDIT_SCORER]" in response_text:
            return "Credit Scorer Agent"
        elif "[EMI_AGENT]" in response_text:
            return "EMI Agent"
        elif "[RISK_ASSESSOR]" in response_text:
            return "Risk Assessor Agent"
        else:
            return "Credit Scorer Agent"  # Default

    def _extract_credit_field(self, user_message: str, missing_fields: list) -> Dict[str, Any]:
        """Extract credit field from user message based on what's missing."""
        extracted = {}
        user_lower = user_message.lower()

        # Extract employment status
        if "employment_status" in missing_fields:
            if any(word in user_lower for word in ["employed", "salaried", "job", "work"]):
                extracted["employment_status"] = "employed"
            elif any(word in user_lower for word in ["self-employed", "freelance", "consultant"]):
                extracted["employment_status"] = "self_employed"
            elif any(word in user_lower for word in ["business owner", "entrepreneur", "own business"]):
                extracted["employment_status"] = "business_owner"
            elif any(word in user_lower for word in ["unemployed", "not working", "jobless"]):
                extracted["employment_status"] = "unemployed"
            elif any(word in user_lower for word in ["retired", "pension"]):
                extracted["employment_status"] = "retired"

        # Extract monthly income
        if "monthly_income" in missing_fields:
            income_patterns = [
                r'₹\s*(\d+(?:,\d+)*(?:\.\d+)?)',
                r'(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:rupees?|rs|inr)?',
                r'(\d+)k',  # e.g., "50k"
                r'(\d+)\s*lakh'
            ]

            for pattern in income_patterns:
                match = re.search(pattern, user_lower)
                if match:
                    income_str = match.group(1).replace(',', '')
                    try:
                        income = float(income_str)
                        # Handle "k" suffix (thousands)
                        if 'k' in user_lower and income < 1000:
                            income *= 1000
                        # Handle lakh
                        if 'lakh' in user_lower:
                            income *= 100000
                        extracted["monthly_income"] = int(income)
                    except ValueError:
                        pass
                    break

        # Extract existing loans count
        if "existing_loans" in missing_fields:
            # Look for numbers
            loan_count_patterns = [
                r'(\d+)\s*(?:loan|loans)',
                r'^(\d+)$',
                r'(?:zero|no|none)',
                r'(?:one|1)',
                r'(?:two|2)',
                r'(?:three|3)'
            ]

            for pattern in loan_count_patterns:
                match = re.search(pattern, user_lower)
                if match:
                    if pattern == r'(?:zero|no|none)':
                        extracted["existing_loans"] = 0
                        extracted["total_existing_emi"] = 0
                    elif pattern == r'(?:one|1)':
                        extracted["existing_loans"] = 1
                    elif pattern == r'(?:two|2)':
                        extracted["existing_loans"] = 2
                    elif pattern == r'(?:three|3)':
                        extracted["existing_loans"] = 3
                    else:
                        try:
                            extracted["existing_loans"] = int(match.group(1))
                        except:
                            pass
                    break

        # Extract total existing EMI (if mentioned)
        if "total_existing_emi" not in extracted and extracted.get("existing_loans", 0) > 0:
            emi_patterns = [
                r'emi.*?₹\s*(\d+(?:,\d+)*)',
                r'₹\s*(\d+(?:,\d+)*)\s*(?:per month|monthly|emi)'
            ]
            for pattern in emi_patterns:
                match = re.search(pattern, user_lower)
                if match:
                    try:
                        extracted["total_existing_emi"] = int(match.group(1).replace(',', ''))
                    except:
                        pass
                    break

        # Extract requested amount
        if "requested_amount" in missing_fields:
            amount_patterns = [
                r'₹\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:lakh|lac)?',
                r'(\d+(?:,\d+)*)\s*(?:lakh|lac|rupees?|rs)',
            ]

            for pattern in amount_patterns:
                match = re.search(pattern, user_lower)
                if match:
                    amount_str = match.group(1).replace(',', '')
                    try:
                        amount = float(amount_str)
                        # Convert lakhs to rupees
                        if 'lakh' in user_lower or 'lac' in user_lower:
                            amount *= 100000
                        extracted["requested_amount"] = int(amount)
                    except ValueError:
                        pass
                    break

        # Extract preferred tenure
        if "preferred_tenure" not in credit_data:
            tenure_patterns = [
                r'(\d+)\s*(?:months?|mon)',
                r'(\d+)\s*(?:years?|yr).*?(?:months?|mon)'
            ]

            for pattern in tenure_patterns:
                match = re.search(pattern, user_lower)
                if match:
                    try:
                        tenure = int(match.group(1))
                        # Convert years to months if needed
                        if 'year' in user_lower:
                            tenure *= 12
                        extracted["preferred_tenure"] = tenure
                    except:
                        pass
                    break

        return extracted

    async def run(self, session: Dict[str, Any], user_message: str) -> Dict[str, Any]:
        """
        Run the Underwriting & Credit Agent.

        Args:
            session: Current session data
            user_message: User's message

        Returns:
            Agent response with message, status, and phase information
        """
        # Get current credit data
        credit_data = session.get("data", {}).get("credit", {})
        kyc_data = session.get("data", {}).get("kyc", {})
        missing_fields = [field for field in self.required_fields if not credit_data.get(field)]

        # Extract credit field from user message
        extracted = self._extract_credit_field(user_message, missing_fields)

        # Update credit data with extracted fields
        credit_data.update(extracted)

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
                {"role": "system", "content": self.get_system_prompt(session)}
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
            clean_text = response_text.replace("[CREDIT_SCORER]", "").replace("[EMI_AGENT]", "").replace(
                "[RISK_ASSESSOR]", "").replace("[TRANSITION_TO_DECISION]", "").strip()

            # Check if all fields collected
            missing_fields_updated = [field for field in self.required_fields if not credit_data.get(field)]
            all_fields_collected = len(missing_fields_updated) == 0

            # Perform credit analysis if all fields collected
            underwriting_data = {}
            if all_fields_collected:
                # Calculate credit score
                age = kyc_data.get("age", 30)
                loan_purpose = session.get("data", {}).get("loan_purpose", "personal")

                credit_score_result = call_tool("calculate_credit_score", {
                    "income": credit_data.get("monthly_income", 0),
                    "loans": credit_data.get("existing_loans", 0),
                    "employment": credit_data.get("employment_status", "employed"),
                    "age": age,
                    "loan_purpose": loan_purpose
                })

                underwriting_data["credit_score"] = credit_score_result.get("score", 650)
                underwriting_data["risk_bucket"] = credit_score_result.get("risk_bucket", "Medium")

                # Calculate EMI options
                requested_amount = credit_data.get("requested_amount", 500000)
                base_rate = 12.0  # Will be adjusted by decision agent

                emi_options = {}
                for tenure in [24, 36, 60]:
                    emi_result = call_tool("calculate_emi", {
                        "principal": requested_amount,
                        "rate": base_rate,
                        "tenure": tenure
                    })
                    emi_options[f"{tenure}_months"] = emi_result.get("emi", 0)

                underwriting_data["emi_options"] = emi_options

                # Calculate DTI ratio
                monthly_income = credit_data.get("monthly_income", 1)
                existing_emi = credit_data.get("total_existing_emi", 0)
                new_emi = emi_options.get("60_months", 0)

                dti_ratio = calculate_dti_ratio(monthly_income, existing_emi, new_emi)
                underwriting_data["dti_ratio"] = round(dti_ratio, 3)

                # Set default tenure if not provided
                if "preferred_tenure" not in credit_data:
                    credit_data["preferred_tenure"] = 60

            # Check if ready to transition
            transition_to_phase = None
            if all_fields_collected:
                transition_to_phase = "decision"

            # Determine status
            status = "credit_complete" if transition_to_phase else "credit_pending"

            # Prepare session updates
            session_updates = {
                "credit": credit_data,
                "underwriting": underwriting_data
            }

            return {
                "message": clean_text,
                "phase": "underwriting",
                "status": status,
                "agent": "Underwriting & Credit Agent",
                "subagent": subagent,
                "session_updates": session_updates,
                "transition_to_phase": transition_to_phase
            }

        except Exception as e:
            print(f"❌ Error in Underwriting Agent: {e}")
            import traceback
            traceback.print_exc()

            return {
                "message": "I apologize, but I'm having trouble processing your financial information. Could you please try again?",
                "phase": "underwriting",
                "status": "credit_pending",
                "agent": "Underwriting & Credit Agent",
                "subagent": "Error Handler",
                "session_updates": {},
                "transition_to_phase": None
            }
