"""
LOS Integration Agent

Purpose:
Final integration: payment scheduling, compliance, data mapping to LOS.

Subagents:
1. Payment Agent – Schedule payout (mock)
2. RBI Compliance Agent – Final compliance checks (mock)
3. Data Mapper Agent – Prepare LOS payload
"""

import os
from typing import Dict, Any
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()


class LOSIntegrationAgent:
    """
    LOS (Loan Origination System) Integration Agent for LoanFlow.
    Handles final compliance checks and disbursement setup.
    """

    def __init__(self):
        pass

    def _schedule_payment(self, session: Dict[str, Any], decision: Dict[str, Any]) -> Dict[str, Any]:
        """
        Schedule loan disbursement (mock implementation).

        Args:
            session: Current session data
            decision: Decision details

        Returns:
            Payment schedule details
        """
        # Calculate disbursement date (T+2 business days)
        disbursement_date = datetime.now() + timedelta(days=2)

        kyc_data = session.get("data", {}).get("kyc", {})

        return {
            "disbursement_date": disbursement_date.strftime("%Y-%m-%d"),
            "amount": decision.get("approved_amount", 0),
            "beneficiary_name": kyc_data.get("full_name", "Unknown"),
            "payment_method": "NEFT/RTGS",
            "status": "scheduled"
        }

    def _run_compliance_checks(self, session: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run final RBI compliance checks (mock implementation).

        Args:
            session: Current session data

        Returns:
            Compliance check results
        """
        kyc_data = session.get("data", {}).get("kyc", {})
        credit_data = session.get("data", {}).get("credit", {})

        checks = {
            "kyc_verified": kyc_data.get("kyc_passed", False),
            "pan_verified": bool(kyc_data.get("pan")),
            "aadhaar_verified": bool(kyc_data.get("aadhaar")),
            "age_compliant": kyc_data.get("age", 0) >= 18,
            "income_verified": credit_data.get("monthly_income", 0) > 0,
            "fraud_check_passed": not kyc_data.get("fraud_flags", []),
            "all_checks_passed": True
        }

        # Update all_checks_passed based on individual checks
        checks["all_checks_passed"] = all([
            checks["kyc_verified"],
            checks["pan_verified"],
            checks["aadhaar_verified"],
            checks["age_compliant"],
            checks["income_verified"],
            checks["fraud_check_passed"]
        ])

        return checks

    def _prepare_los_payload(self, session: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare data for LOS integration (mock implementation).

        Args:
            session: Current session data

        Returns:
            LOS payload dictionary
        """
        kyc_data = session.get("data", {}).get("kyc", {})
        credit_data = session.get("data", {}).get("credit", {})
        underwriting_data = session.get("data", {}).get("underwriting", {})
        sanction_data = session.get("data", {}).get("sanction", {})

        # Map to LOS format
        los_payload = {
            "application_id": session.get("id"),
            "application_date": session.get("created_at"),
            "loan_type": session.get("data", {}).get("loan_type", "personal"),
            "applicant": {
                "full_name": kyc_data.get("full_name"),
                "pan": kyc_data.get("pan"),
                "aadhaar": kyc_data.get("aadhaar"),
                "dob": kyc_data.get("dob"),
                "age": kyc_data.get("age"),
                "address": kyc_data.get("address")
            },
            "financial": {
                "employment_status": credit_data.get("employment_status"),
                "monthly_income": credit_data.get("monthly_income"),
                "existing_loans": credit_data.get("existing_loans"),
                "total_existing_emi": credit_data.get("total_existing_emi", 0)
            },
            "underwriting": {
                "credit_score": underwriting_data.get("credit_score"),
                "risk_bucket": underwriting_data.get("risk_bucket"),
                "dti_ratio": underwriting_data.get("dti_ratio")
            },
            "loan_details": {
                "requested_amount": credit_data.get("requested_amount"),
                "approved_amount": credit_data.get("requested_amount"),  # Should come from decision
                "interest_rate": 12.0,  # Should come from decision
                "tenure_months": credit_data.get("preferred_tenure", 60),
                "monthly_emi": underwriting_data.get("emi_options", {}).get("60_months", 0)
            },
            "documents": {
                "sanction_letter": sanction_data.get("sanction_letter_url"),
                "esign_url": sanction_data.get("esign_url"),
                "signature_status": sanction_data.get("status", "pending_signature")
            },
            "timestamp": datetime.now().isoformat()
        }

        return los_payload

    async def run(self, session: Dict[str, Any], user_message: str) -> Dict[str, Any]:
        """
        Run the LOS Integration Agent.

        Args:
            session: Current session data
            user_message: User's message

        Returns:
            Agent response with LOS integration details
        """
        try:
            kyc_data = session.get("data", {}).get("kyc", {})
            credit_data = session.get("data", {}).get("credit", {})
            applicant_name = kyc_data.get("full_name", "there")

            # Reconstruct decision info
            decision = {
                "approved_amount": credit_data.get("requested_amount", 0),
                "interest_rate": 12.0,
                "tenure_months": credit_data.get("preferred_tenure", 60)
            }

            # Run all subagent tasks

            # Subagent 1: RBI Compliance Agent
            compliance_result = self._run_compliance_checks(session)

            if not compliance_result["all_checks_passed"]:
                return {
                    "message": "I apologize, but there's a compliance issue that needs to be resolved before we can proceed with disbursement. Our team will contact you shortly.",
                    "phase": "los",
                    "status": "los_pending",
                    "agent": "LOS Integration Agent",
                    "subagent": "RBI Compliance Agent",
                    "session_updates": {
                        "compliance": compliance_result
                    },
                    "transition_to_phase": None
                }

            # Subagent 2: Payment Agent
            payment_schedule = self._schedule_payment(session, decision)

            # Subagent 3: Data Mapper Agent
            los_payload = self._prepare_los_payload(session)

            # Log LOS payload (mock integration)
            print(f"""
🔄 ===== LOS INTEGRATION =====
Application ID: {session.get('id')}
Applicant: {applicant_name}
Amount: ₹{decision['approved_amount']:,}
Disbursement Date: {payment_schedule['disbursement_date']}

LOS Payload:
{los_payload}
============================
            """)

            # Prepare success message
            message = f"""Excellent, {applicant_name}! Your loan is now being processed for disbursement.

✅ **Compliance Checks:** All passed
💰 **Disbursement Amount:** ₹{decision['approved_amount']:,}
📅 **Expected Disbursement:** {payment_schedule['disbursement_date']}
💳 **Payment Method:** {payment_schedule['payment_method']}

Your loan has been successfully integrated into our Loan Origination System. The funds will be disbursed to your registered bank account within 2 business days.

You'll receive:
- SMS confirmation when disbursement is initiated
- Email receipt with transaction details
- Monthly EMI reminders

Thank you for choosing LoanFlow! Is there anything else you'd like to know?"""

            # Store LOS details
            session_updates = {
                "los": {
                    "payment_schedule": payment_schedule,
                    "compliance_result": compliance_result,
                    "los_payload": los_payload,
                    "integrated_at": datetime.now().isoformat(),
                    "status": "complete"
                }
            }

            # Transition to done
            transition_to_phase = "done"

            # Determine status
            status = "los_complete"

            # Rotate through subagents for display
            subagents = ["Payment Agent", "RBI Compliance Agent", "Data Mapper Agent"]
            subagent_index = len(session.get("history", [])) % len(subagents)
            subagent = subagents[subagent_index]

            return {
                "message": message,
                "phase": "los",
                "status": status,
                "agent": "LOS Integration Agent",
                "subagent": subagent,
                "session_updates": session_updates,
                "transition_to_phase": transition_to_phase
            }

        except Exception as e:
            print(f"❌ Error in LOS Agent: {e}")
            import traceback
            traceback.print_exc()

            return {
                "message": "I apologize, but I'm having trouble processing your disbursement. Our team will contact you shortly to complete the process.",
                "phase": "los",
                "status": "los_pending",
                "agent": "LOS Integration Agent",
                "subagent": "Error Handler",
                "session_updates": {},
                "transition_to_phase": None
            }
