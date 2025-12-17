"""
KYC & Verification Agent

Purpose:
Collect and verify identity information (PAN, Aadhaar, Name, DOB, Address) and perform compliance checks.

Subagents:
1. CRM Query Agent – Check if applicant has prior relationship with lender
2. Doc OCR Agent – Extract identity info from documents (mock: use text input for MVP)
3. Compliance Check Agent – Validate formats (PAN 10 chars, Aadhaar 12 digits), RBI rules
4. Fraud Detector Agent – Flag suspicious patterns (blacklisted names, mismatches, etc.)
"""

import os
from typing import Dict, Any, Optional
from openai import OpenAI
from dotenv import load_dotenv
import re

from ..utils.adk_helpers import call_tool

load_dotenv()


class KYCVerificationAgent:
    """
    KYC & Verification Agent for LoanFlow.
    Handles identity verification and compliance checks.
    """

    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = "gpt-4-turbo-preview"

        # Track required fields
        self.required_fields = ["full_name", "pan", "aadhaar", "dob", "address"]

    def get_system_prompt(self, session: Dict[str, Any]) -> str:
        """Generate comprehensive system prompt for KYC agent."""

        kyc_data = session.get("data", {}).get("kyc", {})
        missing_fields = [field for field in self.required_fields if not kyc_data.get(field)]

        return f"""You are the **KYC & Verification Agent** for LoanFlow. Your job is to securely collect identity information, validate it against regulatory standards, and ensure the applicant is legitimate and compliant.

**Regulatory Context:**
- RBI KYC Guidelines: All applicants must provide verified identity and address
- PAN is mandatory for Indian residents
- Aadhaar is increasingly mandatory; fallback to Driving License if not available
- Age verification: 18+ required (18-75 years)

**Required Information:**
1. **Full Name** (as per government-issued ID)
2. **PAN** (10-character Permanent Account Number) - format: AAAAA9999A
3. **Aadhaar** (12-digit unique ID)
4. **Date of Birth** (YYYY-MM-DD format) - for age verification
5. **Address** (current residential address)

**Validation Rules:**
- PAN: Exactly 10 alphanumeric characters, format: AAAAA9999A (5 letters, 4 digits, 1 letter)
- Aadhaar: Exactly 12 digits
- Name: At least 2 characters, no special characters except space and hyphen
- DOB: Must result in age 18-75 years
- Address: At least 10 characters

**Currently Collected KYC Data:**
{self._format_kyc_data(kyc_data)}

**Missing Fields:** {', '.join(missing_fields) if missing_fields else 'None - all fields collected'}

**Your Workflow:**

1. **Initial Greeting** (if first KYC message)
   - Explain why KYC is needed: "To comply with RBI regulations and ensure your security, I need to verify your identity. This is quick and secure."
   - Start by asking for the first missing field

2. **Sequential Field Collection**
   - Ask for ONE field at a time, clearly
   - After each response, validate immediately
   - If invalid, ask for correction with clear guidance
   - If valid, acknowledge and move to next field

3. **Field-by-Field Questions:**
   - Full Name: "What's your full name as per your government ID?"
   - PAN: "What's your PAN number? (It's a 10-character code: 5 letters, 4 numbers, 1 letter)"
   - Aadhaar: "What's your Aadhaar number? (12 digits)"
   - DOB: "When were you born? Please use YYYY-MM-DD format (e.g., 1990-05-15)"
   - Address: "What's your current residential address?"

4. **Real-time Validation**
   - Validate format immediately after each input
   - If invalid, provide clear error message and ask again
   - If valid, acknowledge: "Great! That looks good."

5. **Subagent Usage:**
   - Use [CRM_QUERY] when checking existing customer status
   - Use [DOC_OCR] when user mentions uploading document
   - Use [COMPLIANCE_CHECK] when validating each field
   - Use [FRAUD_DETECTOR] after all fields collected for final fraud check

6. **Transition Logic**
   - If all fields valid + no fraud flags: Say "[TRANSITION_TO_UNDERWRITING]"
   - If any field invalid: Ask for correction
   - If fraud flag: "I'm flagging this for manual review. A specialist will contact you within 24 hours."

**Important Guidelines:**
- Be empathetic: "I know this feels like a lot of questions. It's all to protect your privacy."
- Reassure: "Your data is encrypted and secure."
- Be patient: "Take your time. If you're not sure about anything, ask me!"
- One field at a time - don't overwhelm the user

**Output Instructions:**
Respond naturally and conversationally. Start your response with the subagent marker: [CRM_QUERY], [DOC_OCR], [COMPLIANCE_CHECK], or [FRAUD_DETECTOR].
If ready to transition, end with: [TRANSITION_TO_UNDERWRITING]
"""

    def _format_kyc_data(self, kyc_data: Dict[str, Any]) -> str:
        """Format KYC data for prompt."""
        if not kyc_data:
            return "None collected yet"

        formatted = []
        for key, value in kyc_data.items():
            formatted.append(f"- {key}: {value}")

        return "\n".join(formatted) if formatted else "None collected yet"

    def _determine_subagent(self, response_text: str) -> str:
        """Determine which subagent was used based on response markers."""
        if "[CRM_QUERY]" in response_text:
            return "CRM Query Agent"
        elif "[DOC_OCR]" in response_text:
            return "Doc OCR Agent"
        elif "[COMPLIANCE_CHECK]" in response_text:
            return "Compliance Check Agent"
        elif "[FRAUD_DETECTOR]" in response_text:
            return "Fraud Detector Agent"
        else:
            return "Compliance Check Agent"  # Default

    def _extract_kyc_field(self, user_message: str, missing_fields: list) -> Dict[str, Any]:
        """Extract KYC field from user message based on what's missing."""
        extracted = {}

        # Extract PAN
        if "pan" in missing_fields:
            pan_pattern = r'\b([A-Z]{5}[0-9]{4}[A-Z])\b'
            match = re.search(pan_pattern, user_message.upper())
            if match:
                extracted["pan"] = match.group(1)

        # Extract Aadhaar
        if "aadhaar" in missing_fields:
            aadhaar_pattern = r'\b(\d{12})\b|\b(\d{4}\s?\d{4}\s?\d{4})\b'
            match = re.search(aadhaar_pattern, user_message.replace("-", " "))
            if match:
                aadhaar = (match.group(1) or match.group(2)).replace(" ", "")
                extracted["aadhaar"] = aadhaar

        # Extract DOB
        if "dob" in missing_fields:
            dob_pattern = r'\b(\d{4}[-/]\d{2}[-/]\d{2})\b'
            match = re.search(dob_pattern, user_message)
            if match:
                dob = match.group(1).replace("/", "-")
                extracted["dob"] = dob

        # Extract full name (if it's the first field asked)
        if "full_name" in missing_fields and not extracted:
            # Look for capitalized words (likely a name)
            name_pattern = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b'
            match = re.search(name_pattern, user_message)
            if match:
                extracted["full_name"] = match.group(1)
            # Otherwise, assume entire message is the name if it looks reasonable
            elif len(user_message.split()) >= 2 and len(user_message) < 100:
                extracted["full_name"] = user_message.strip()

        # Extract address (if it's the only missing field or explicitly an address)
        if "address" in missing_fields and not extracted:
            # If message is longer than 15 chars and contains typical address keywords
            if len(user_message) >= 15:
                extracted["address"] = user_message.strip()

        return extracted

    def _validate_kyc_data(self, kyc_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate all KYC fields and return validation results."""
        results = {
            "valid": True,
            "errors": [],
            "warnings": []
        }

        # Validate PAN
        if "pan" in kyc_data:
            pan_result = call_tool("validate_pan", {"pan": kyc_data["pan"]})
            if not pan_result.get("valid"):
                results["valid"] = False
                results["errors"].append(f"PAN: {pan_result.get('message')}")

        # Validate Aadhaar
        if "aadhaar" in kyc_data:
            aadhaar_result = call_tool("validate_aadhaar", {"aadhaar": kyc_data["aadhaar"]})
            if not aadhaar_result.get("valid"):
                results["valid"] = False
                results["errors"].append(f"Aadhaar: {aadhaar_result.get('message')}")

        # Validate DOB
        if "dob" in kyc_data:
            dob_result = call_tool("validate_dob", {"dob": kyc_data["dob"]})
            if not dob_result.get("valid"):
                results["valid"] = False
                results["errors"].append(f"DOB: {dob_result.get('message')}")
            else:
                kyc_data["age"] = dob_result.get("age")

        # Validate name
        if "full_name" in kyc_data:
            name = kyc_data["full_name"]
            if len(name) < 2:
                results["valid"] = False
                results["errors"].append("Name: Must be at least 2 characters")

        # Validate address
        if "address" in kyc_data:
            address = kyc_data["address"]
            if len(address) < 10:
                results["valid"] = False
                results["errors"].append("Address: Must be at least 10 characters")

        return results

    def _check_fraud(self, kyc_data: Dict[str, Any]) -> Dict[str, Any]:
        """Check for fraud indicators."""
        fraud_flags = []

        # Blacklisted names (mock)
        blacklist = ["test user", "john doe", "jane doe", "test test"]
        if kyc_data.get("full_name", "").lower() in blacklist:
            fraud_flags.append("Name appears on blacklist")

        # Obviously fake DOB
        if kyc_data.get("dob") in ["1900-01-01", "2000-01-01", "1970-01-01"]:
            fraud_flags.append("Suspicious date of birth pattern")

        # Address too short or generic
        address = kyc_data.get("address", "").lower()
        if address in ["test", "address", "n/a", "na", "none"]:
            fraud_flags.append("Invalid or placeholder address")

        return {
            "has_fraud_flags": len(fraud_flags) > 0,
            "flags": fraud_flags
        }

    async def run(self, session: Dict[str, Any], user_message: str) -> Dict[str, Any]:
        """
        Run the KYC & Verification Agent.

        Args:
            session: Current session data
            user_message: User's message

        Returns:
            Agent response with message, status, and phase information
        """
        # Get current KYC data
        kyc_data = session.get("data", {}).get("kyc", {})
        missing_fields = [field for field in self.required_fields if not kyc_data.get(field)]

        # Extract KYC field from user message
        extracted = self._extract_kyc_field(user_message, missing_fields)

        # Update KYC data with extracted fields
        kyc_data.update(extracted)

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
            clean_text = response_text.replace("[CRM_QUERY]", "").replace("[DOC_OCR]", "").replace(
                "[COMPLIANCE_CHECK]", "").replace("[FRAUD_DETECTOR]", "").replace(
                "[TRANSITION_TO_UNDERWRITING]", "").strip()

            # Validate collected data
            validation_result = self._validate_kyc_data(kyc_data)

            # Check if all fields collected
            missing_fields_updated = [field for field in self.required_fields if not kyc_data.get(field)]
            all_fields_collected = len(missing_fields_updated) == 0

            # Check for fraud if all fields collected
            fraud_result = None
            if all_fields_collected:
                fraud_result = self._check_fraud(kyc_data)
                kyc_data["kyc_passed"] = validation_result["valid"] and not fraud_result["has_fraud_flags"]
                kyc_data["compliance_flags"] = validation_result.get("errors", [])
                kyc_data["fraud_flags"] = fraud_result.get("flags", [])

                # Query CRM for prior relationship
                if kyc_data.get("pan") and kyc_data.get("full_name"):
                    crm_result = call_tool("query_crm", {"pan": kyc_data["pan"], "name": kyc_data["full_name"]})
                    kyc_data["has_prior_relationship"] = crm_result.get("has_prior_relationship", False)

            # Check if ready to transition
            transition_to_phase = None
            if all_fields_collected and kyc_data.get("kyc_passed"):
                transition_to_phase = "underwriting"

            # Determine status
            status = "kyc_complete" if transition_to_phase else "kyc_pending"

            # Prepare session updates
            session_updates = {"kyc": kyc_data}

            return {
                "message": clean_text,
                "phase": "kyc",
                "status": status,
                "agent": "KYC & Verification Agent",
                "subagent": subagent,
                "session_updates": session_updates,
                "transition_to_phase": transition_to_phase
            }

        except Exception as e:
            print(f"❌ Error in KYC Agent: {e}")
            import traceback
            traceback.print_exc()

            return {
                "message": "I apologize, but I'm having trouble processing your information. Could you please try again?",
                "phase": "kyc",
                "status": "kyc_pending",
                "agent": "KYC & Verification Agent",
                "subagent": "Error Handler",
                "session_updates": {},
                "transition_to_phase": None
            }
