"""
Google ADK integration for agent routing and tool definitions.

For MVP, keep it simple:
1. Define tools (functions) that sub-agents can call
2. Use ADK to route user message to appropriate agent
3. Let agents return structured responses
"""

from typing import Any, Dict
import re
from datetime import datetime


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
    "validate_dob": {
        "description": "Validate date of birth and calculate age",
        "parameters": {
            "dob": "Date of birth in YYYY-MM-DD format"
        }
    },
    "calculate_credit_score": {
        "description": "Calculate credit score based on financial data",
        "parameters": {
            "income": "Monthly income",
            "loans": "Number of existing loans",
            "employment": "Employment status",
            "age": "Applicant age",
            "loan_purpose": "Purpose of loan"
        }
    },
    "calculate_emi": {
        "description": "Calculate EMI for given loan parameters",
        "parameters": {
            "principal": "Loan amount",
            "rate": "Annual interest rate",
            "tenure": "Tenure in months"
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


def call_tool(tool_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Execute tool and return result."""

    if tool_name == "query_crm":
        # Mock: return random prior relationship based on name
        name = params.get("name", "").lower()
        has_prior = len(name) % 2 == 0  # Simple mock logic
        return {
            "has_prior_relationship": has_prior,
            "message": "Customer found in CRM" if has_prior else "New customer"
        }

    elif tool_name == "validate_pan":
        pan = params.get("pan", "")
        # PAN format: AAAAA9999A (5 letters, 4 digits, 1 letter)
        pattern = r'^[A-Z]{5}[0-9]{4}[A-Z]$'
        is_valid = bool(re.match(pattern, pan))
        return {
            "valid": is_valid,
            "message": "Valid PAN format" if is_valid else "Invalid PAN format. Expected: AAAAA9999A"
        }

    elif tool_name == "validate_aadhaar":
        aadhaar = params.get("aadhaar", "").replace(" ", "").replace("-", "")
        # Aadhaar: 12 digits
        is_valid = len(aadhaar) == 12 and aadhaar.isdigit()
        return {
            "valid": is_valid,
            "message": "Valid Aadhaar format" if is_valid else "Invalid Aadhaar format. Expected: 12 digits"
        }

    elif tool_name == "validate_dob":
        dob_str = params.get("dob", "")
        try:
            dob = datetime.strptime(dob_str, "%Y-%m-%d")
            today = datetime.now()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

            if age < 18:
                return {"valid": False, "age": age, "message": "Applicant must be at least 18 years old"}
            elif age > 75:
                return {"valid": False, "age": age, "message": "Applicant age exceeds maximum limit of 75"}
            else:
                return {"valid": True, "age": age, "message": f"Valid age: {age} years"}
        except ValueError:
            return {"valid": False, "age": None, "message": "Invalid date format. Expected: YYYY-MM-DD"}

    elif tool_name == "calculate_credit_score":
        # Comprehensive credit scoring algorithm
        income = params.get("income", 0)
        loans = params.get("loans", 0)
        employment = params.get("employment", "")
        age = params.get("age", 30)
        loan_purpose = params.get("loan_purpose", "")

        base_score = 650

        # Income Factor
        if income >= 200000:
            base_score += 150
        elif income >= 100000:
            base_score += 100
        elif income >= 50000:
            base_score += 50
        elif income >= 20000:
            base_score += 20
        else:
            base_score -= 50

        # Employment Stability
        if employment == "business_owner":
            base_score += 80
        elif employment == "employed":
            base_score += 60
        elif employment == "self_employed":
            base_score += 20
        else:
            base_score -= 40

        # Existing Loan Count
        if loans == 0:
            base_score += 40
        elif loans <= 2:
            base_score += 10
        elif loans <= 4:
            base_score -= 20
        else:
            base_score -= 60

        # Age & Life Stage
        if 25 <= age <= 45:
            base_score += 30
        elif 18 <= age < 25:
            base_score += 10
        elif 45 < age <= 60:
            base_score += 15
        else:
            base_score -= 10

        # Loan Purpose Modifier
        if loan_purpose in ["education", "medical", "emergency"]:
            base_score += 20
        elif loan_purpose in ["home", "auto"]:
            base_score += 10
        elif loan_purpose in ["debt_consolidation"]:
            base_score += 5
        elif loan_purpose in ["travel", "personal_expense"]:
            base_score += 0
        else:
            base_score -= 20

        # Final score (capped between 300-900)
        final_score = max(300, min(900, base_score))

        # Determine risk bucket
        if final_score >= 750:
            risk_bucket = "Low"
        elif final_score >= 650:
            risk_bucket = "Medium"
        elif final_score >= 550:
            risk_bucket = "High"
        else:
            risk_bucket = "Very High"

        return {
            "score": final_score,
            "risk_bucket": risk_bucket,
            "message": f"Credit score: {final_score}/900 ({risk_bucket} Risk)"
        }

    elif tool_name == "calculate_emi":
        principal = params.get("principal", 0)
        rate = params.get("rate", 10)  # Annual rate
        tenure = params.get("tenure", 60)  # Months

        # EMI = P × r × (1+r)^n / [(1+r)^n – 1]
        # where r = monthly interest rate
        monthly_rate = rate / 12 / 100

        if monthly_rate == 0:
            emi = principal / tenure
        else:
            emi = principal * monthly_rate * ((1 + monthly_rate) ** tenure) / (((1 + monthly_rate) ** tenure) - 1)

        total_payment = emi * tenure
        total_interest = total_payment - principal

        return {
            "emi": round(emi, 2),
            "total_payment": round(total_payment, 2),
            "total_interest": round(total_interest, 2),
            "message": f"EMI: ₹{round(emi, 2):,}/month for {tenure} months"
        }

    elif tool_name == "generate_sanction_letter":
        # Mock: return URL to sanction letter
        amount = params.get("amount", 0)
        applicant_name = params.get("applicant_name", "Unknown")
        return {
            "url": f"/mock/sanction/{applicant_name.replace(' ', '_')}_{amount}.pdf",
            "message": "Sanction letter generated successfully"
        }

    return {"error": "Unknown tool", "message": f"Tool '{tool_name}' not found"}


def calculate_dti_ratio(monthly_income: float, existing_emi: float, new_emi: float) -> float:
    """Calculate Debt-to-Income ratio."""
    if monthly_income <= 0:
        return 0.0
    return (existing_emi + new_emi) / monthly_income


def get_interest_rate_for_score(credit_score: int, loan_type: str = "personal") -> float:
    """Determine interest rate based on credit score and loan type."""

    base_rate_personal = 12.0
    base_rate_business = 14.0

    base_rate = base_rate_business if loan_type == "business" else base_rate_personal

    if credit_score >= 750:
        return max(9.5, base_rate - 2.5)
    elif credit_score >= 700:
        return max(11.0, base_rate - 1.0)
    elif credit_score >= 650:
        return base_rate + 2.0
    elif credit_score >= 600:
        return base_rate + 4.0
    else:
        return base_rate + 6.0
