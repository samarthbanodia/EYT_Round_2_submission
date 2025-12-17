"""
Decision / Policy Agent

Purpose:
Make final approval/rejection decision based on credit score, policy rules, and LLM reasoning.

Subagents:
1. Rules Agent – Apply deterministic approval rules
2. Exception Detector Agent – Flag edge cases for manual review
3. LLM Explanation Agent – Claude-based; generate natural-language reasoning
"""

import os
from typing import Dict, Any
from openai import OpenAI
from dotenv import load_dotenv

from ..utils.adk_helpers import call_tool, get_interest_rate_for_score

load_dotenv()


class DecisionPolicyAgent:
    """
    Decision / Policy Agent for LoanFlow.
    Makes final approval/rejection decision and provides explanation.
    """

    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = "gpt-4-turbo-preview"

    def _apply_decision_rules(self, session: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply deterministic decision rules based on credit score and other factors.

        Returns:
            Decision dictionary with status, amount, rate, etc.
        """
        credit_data = session.get("data", {}).get("credit", {})
        underwriting_data = session.get("data", {}).get("underwriting", {})
        kyc_data = session.get("data", {}).get("kyc", {})

        credit_score = underwriting_data.get("credit_score", 650)
        monthly_income = credit_data.get("monthly_income", 0)
        requested_amount = credit_data.get("requested_amount", 0)
        tenure_months = credit_data.get("preferred_tenure", 60)
        dti_ratio = underwriting_data.get("dti_ratio", 0)
        loan_type = session.get("data", {}).get("loan_type", "personal")

        decision = {
            "status": "rejected",
            "approved_amount": 0,
            "requested_amount": requested_amount,
            "interest_rate": 0,
            "tenure_months": tenure_months,
            "monthly_emi": 0,
            "credit_score": credit_score,
            "reason": "",
            "conditions": [],
            "manual_review_required": False,
            "escalation_notes": None
        }

        # Apply decision rules based on credit score
        if credit_score >= 750:
            # Approved
            decision["status"] = "approved"
            interest_rate = get_interest_rate_for_score(credit_score, loan_type)
            approved_amount = min(requested_amount, monthly_income * 12)

            decision["approved_amount"] = approved_amount
            decision["interest_rate"] = round(interest_rate, 2)
            decision["reason"] = "Strong credit profile with excellent score"

            # Calculate EMI
            emi_result = call_tool("calculate_emi", {
                "principal": approved_amount,
                "rate": interest_rate,
                "tenure": tenure_months
            })
            decision["monthly_emi"] = round(emi_result.get("emi", 0), 2)

        elif credit_score >= 700:
            # Approved with slightly reduced amount
            decision["status"] = "approved"
            interest_rate = get_interest_rate_for_score(credit_score, loan_type)
            approved_amount = min(int(requested_amount * 0.9), monthly_income * 10)

            decision["approved_amount"] = approved_amount
            decision["interest_rate"] = round(interest_rate, 2)
            decision["reason"] = "Good credit profile"

            # Calculate EMI
            emi_result = call_tool("calculate_emi", {
                "principal": approved_amount,
                "rate": interest_rate,
                "tenure": tenure_months
            })
            decision["monthly_emi"] = round(emi_result.get("emi", 0), 2)

        elif credit_score >= 650:
            # Conditionally approved
            decision["status"] = "conditional"
            interest_rate = get_interest_rate_for_score(credit_score, loan_type)
            approved_amount = min(int(requested_amount * 0.7), monthly_income * 8)

            decision["approved_amount"] = approved_amount
            decision["interest_rate"] = round(interest_rate, 2)
            decision["reason"] = "Moderate credit profile - conditional approval"
            decision["conditions"] = [
                "Co-applicant recommended for better terms",
                "Slightly higher interest rate than premium offers"
            ]

            # Calculate EMI
            emi_result = call_tool("calculate_emi", {
                "principal": approved_amount,
                "rate": interest_rate,
                "tenure": tenure_months
            })
            decision["monthly_emi"] = round(emi_result.get("emi", 0), 2)

        elif credit_score >= 600:
            # Conditionally approved with strict conditions
            decision["status"] = "conditional"
            interest_rate = get_interest_rate_for_score(credit_score, loan_type)
            approved_amount = min(int(requested_amount * 0.5), monthly_income * 5)

            decision["approved_amount"] = approved_amount
            decision["interest_rate"] = round(interest_rate, 2)
            decision["reason"] = "Below-average credit profile - requires additional verification"
            decision["conditions"] = [
                "Co-applicant REQUIRED",
                "Manual review needed",
                "Higher documentation requirements"
            ]
            decision["manual_review_required"] = True
            decision["escalation_notes"] = "Credit score below 650 - requires manual approval"

            # Calculate EMI
            emi_result = call_tool("calculate_emi", {
                "principal": approved_amount,
                "rate": interest_rate,
                "tenure": tenure_months
            })
            decision["monthly_emi"] = round(emi_result.get("emi", 0), 2)

        else:
            # Rejected
            decision["status"] = "rejected"
            decision["reason"] = "Credit profile below acceptable threshold"
            decision["conditions"] = [
                "Reapply after 3 months with improved credit history",
                "Consider securing a co-applicant with higher credit score",
                "Reduce requested loan amount significantly"
            ]

        # Check for exception flags (DTI too high)
        if dti_ratio > 0.70:
            decision["manual_review_required"] = True
            decision["escalation_notes"] = f"High DTI ratio: {dti_ratio:.2%} - requires manual review"

            if decision["status"] == "approved":
                decision["status"] = "conditional"
                decision["conditions"].append(f"High debt-to-income ratio ({dti_ratio:.0%})")

        # Check age edge cases
        age = kyc_data.get("age")
        if age and (age < 21 or age > 65):
            decision["manual_review_required"] = True
            decision["escalation_notes"] = f"Age edge case: {age} years - requires manual review"

        return decision

    def get_system_prompt(self, session: Dict[str, Any], decision: Dict[str, Any]) -> str:
        """Generate system prompt for LLM Explanation Agent."""

        return f"""You are the **LLM Explanation Agent**, part of the Decision / Policy Agent for LoanFlow.

Your job is to provide a clear, empathetic, and detailed explanation of the loan decision to the applicant.

**Applicant Information:**
- Name: {session.get('data', {}).get('kyc', {}).get('full_name', 'Unknown')}
- Credit Score: {decision['credit_score']}/900
- Requested Amount: ₹{decision['requested_amount']:,}

**Decision Details:**
- Status: {decision['status'].upper()}
- Approved Amount: ₹{decision['approved_amount']:,}
- Interest Rate: {decision['interest_rate']}% p.a.
- Tenure: {decision['tenure_months']} months
- Monthly EMI: ₹{decision['monthly_emi']:,}
- Reason: {decision['reason']}
- Conditions: {', '.join(decision['conditions']) if decision['conditions'] else 'None'}

**Your Task:**

Generate a warm, empathetic explanation of the decision that:

1. **For Approved Applications:**
   - Congratulate them warmly
   - Clearly state approved amount, rate, EMI, and tenure
   - Explain WHY they were approved (highlight their strengths: good income, stable employment, etc.)
   - Mention next steps: "You'll receive the sanction letter shortly"
   - Be encouraging and positive

2. **For Conditional Applications:**
   - State that preliminary approval is granted but conditions apply
   - Clearly list all conditions
   - Explain what they need to do to finalize approval
   - Be supportive: "We want to help you get this loan"

3. **For Rejected Applications:**
   - Be empathetic and constructive
   - Explain the main reasons (without being harsh)
   - Provide clear alternatives and actionable advice
   - Offer a timeline for reapplying
   - Be encouraging: "This is not permanent. Here's how to improve..."

**Tone Guidelines:**
- Clear and transparent
- Empathetic and supportive
- Concise (3-5 sentences)
- No jargon
- Focus on facts and next steps

**Output Instructions:**
Write a single conversational paragraph explaining the decision. Start with [LLM_EXPLANATION] marker.
If the decision is approved or conditional, end with [TRANSITION_TO_SANCTION].
"""

    async def run(self, session: Dict[str, Any], user_message: str) -> Dict[str, Any]:
        """
        Run the Decision / Policy Agent.

        Args:
            session: Current session data
            user_message: User's message (usually automatic transition)

        Returns:
            Agent response with decision details
        """
        try:
            # Apply deterministic decision rules
            decision = self._apply_decision_rules(session)

            # Build context for LLM explanation
            history = [
                {
                    "role": "user",
                    "content": f"Please explain the loan decision for this applicant. User said: {user_message}"
                }
            ]

            # Call OpenAI API for explanation
            # Add system message to the beginning of messages
            messages = [
                {"role": "system", "content": self.get_system_prompt(session, decision)}
            ] + history

            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=512,
                messages=messages
            )

            response_text = response.choices[0].message.content

            # Clean up response text
            clean_text = response_text.replace("[LLM_EXPLANATION]", "").replace("[TRANSITION_TO_SANCTION]", "").strip()

            # Determine subagent (always goes through all three in sequence)
            subagent = "LLM Explanation Agent"

            # Check if ready to transition (only if approved or conditional)
            transition_to_phase = None
            if decision["status"] in ["approved", "conditional"]:
                transition_to_phase = "sanction"

            # Determine status
            status = "decision_made"

            return {
                "message": clean_text,
                "phase": "decision",
                "status": status,
                "agent": "Decision / Policy Agent",
                "subagent": subagent,
                "decision": decision,
                "session_updates": {},
                "transition_to_phase": transition_to_phase
            }

        except Exception as e:
            print(f"❌ Error in Decision Agent: {e}")
            import traceback
            traceback.print_exc()

            return {
                "message": "I apologize, but I'm having trouble processing the decision. Please wait a moment while we review your application.",
                "phase": "decision",
                "status": "decision_made",
                "agent": "Decision / Policy Agent",
                "subagent": "Error Handler",
                "decision": None,
                "session_updates": {},
                "transition_to_phase": None
            }
