"""
Sanction / Document Agent

Purpose:
Generate sanction documents, setup e-signature, and notify applicant.

Subagents:
1. PDF Gen Agent – Generate sanction letter (mock: return URL)
2. E-signature Agent – Setup e-sign flow (mock: return link)
3. Email/SMS Agent – Send notifications (mock: log to console)
"""

import os
from typing import Dict, Any
from datetime import datetime
from dotenv import load_dotenv

from ..utils.adk_helpers import call_tool

load_dotenv()


class SanctionDocumentAgent:
    """
    Sanction / Document Agent for LoanFlow.
    Handles document generation and e-signature setup.
    """

    def __init__(self):
        pass

    def _generate_sanction_letter(self, session: Dict[str, Any], decision: Dict[str, Any]) -> str:
        """
        Generate sanction letter (mock implementation).

        Args:
            session: Current session data
            decision: Decision details

        Returns:
            URL to sanction letter PDF
        """
        kyc_data = session.get("data", {}).get("kyc", {})
        applicant_name = kyc_data.get("full_name", "Applicant")

        # Use tool to generate PDF (mock)
        result = call_tool("generate_sanction_letter", {
            "applicant_name": applicant_name,
            "amount": decision.get("approved_amount", 0),
            "rate": decision.get("interest_rate", 0)
        })

        return result.get("url", "/mock/sanction/letter.pdf")

    def _setup_esignature(self, session: Dict[str, Any]) -> str:
        """
        Setup e-signature flow (mock implementation).

        Args:
            session: Current session data

        Returns:
            URL to e-signature page
        """
        session_id = session.get("id", "unknown")
        return f"/mock/esign/{session_id}"

    def _send_notifications(self, session: Dict[str, Any], sanction_url: str, esign_url: str):
        """
        Send email and SMS notifications (mock implementation).

        Args:
            session: Current session data
            sanction_url: URL to sanction letter
            esign_url: URL to e-signature page
        """
        kyc_data = session.get("data", {}).get("kyc", {})
        applicant_name = kyc_data.get("full_name", "Applicant")

        print(f"""
📧 ===== EMAIL NOTIFICATION =====
To: {applicant_name}
Subject: Your Loan is Approved - LoanFlow

Dear {applicant_name},

Congratulations! Your loan application has been approved.

Sanction Letter: {sanction_url}
E-Sign Document: {esign_url}

Please review and sign the documents to proceed with disbursement.

Best regards,
LoanFlow Team
================================
        """)

        print(f"""
📱 ===== SMS NOTIFICATION =====
To: {applicant_name}
Message: Your loan is approved! View sanction letter and sign documents at: {esign_url}
================================
        """)

    async def run(self, session: Dict[str, Any], user_message: str) -> Dict[str, Any]:
        """
        Run the Sanction / Document Agent.

        Args:
            session: Current session data
            user_message: User's message (usually automatic transition)

        Returns:
            Agent response with sanction details
        """
        try:
            # Get decision from previous phase
            decision = None
            for msg in reversed(session.get("history", [])):
                if msg.get("role") == "agent" and "decision" in str(msg):
                    # Decision is in the session data, not history
                    break

            # Decision should be in the master agent response, but we'll reconstruct from session
            credit_data = session.get("data", {}).get("credit", {})
            underwriting_data = session.get("data", {}).get("underwriting", {})
            kyc_data = session.get("data", {}).get("kyc", {})

            # Reconstruct basic decision info
            decision = {
                "approved_amount": credit_data.get("requested_amount", 0),
                "interest_rate": 12.0,  # Default rate
                "tenure_months": credit_data.get("preferred_tenure", 60),
                "monthly_emi": underwriting_data.get("emi_options", {}).get("60_months", 0)
            }

            # Generate documents using subagents
            # Subagent 1: PDF Gen Agent
            sanction_url = self._generate_sanction_letter(session, decision)

            # Subagent 2: E-signature Agent
            esign_url = self._setup_esignature(session)

            # Subagent 3: Email/SMS Agent
            self._send_notifications(session, sanction_url, esign_url)

            # Prepare response message
            applicant_name = kyc_data.get("full_name", "there")

            message = f"""Great news, {applicant_name}! Your loan has been sanctioned.

I've prepared your sanction letter and set up the e-signature process.

📄 **Sanction Letter:** {sanction_url}
✍️ **E-Sign Documents:** {esign_url}

You've also received an email and SMS with these links. Please review the documents and sign them electronically to proceed with disbursement.

Once signed, we'll move to the final step: setting up your loan disbursement.

Would you like to proceed with signing now, or do you have any questions about the sanction letter?"""

            # Store sanction details
            session_updates = {
                "sanction": {
                    "sanction_letter_url": sanction_url,
                    "esign_url": esign_url,
                    "generated_at": datetime.now().isoformat(),
                    "status": "pending_signature"
                }
            }

            # Check if user wants to proceed to LOS
            transition_to_phase = None
            user_lower = user_message.lower()
            if any(phrase in user_lower for phrase in ["yes", "proceed", "continue", "signed", "done", "next"]):
                transition_to_phase = "los"
                session_updates["sanction"]["status"] = "signed"

            # Determine status
            status = "sanction_complete" if transition_to_phase else "sanction_pending"

            # Rotate through subagents for display (we use all 3 in sequence)
            subagents = ["PDF Gen Agent", "E-signature Agent", "Email/SMS Agent"]
            # Use a simple hash of session ID to pick one for display
            subagent_index = len(session.get("history", [])) % len(subagents)
            subagent = subagents[subagent_index]

            return {
                "message": message,
                "phase": "sanction",
                "status": status,
                "agent": "Sanction / Document Agent",
                "subagent": subagent,
                "session_updates": session_updates,
                "transition_to_phase": transition_to_phase
            }

        except Exception as e:
            print(f"❌ Error in Sanction Agent: {e}")
            import traceback
            traceback.print_exc()

            return {
                "message": "I apologize, but I'm having trouble generating your sanction documents. Please wait a moment while we prepare them.",
                "phase": "sanction",
                "status": "sanction_pending",
                "agent": "Sanction / Document Agent",
                "subagent": "Error Handler",
                "session_updates": {},
                "transition_to_phase": None
            }
