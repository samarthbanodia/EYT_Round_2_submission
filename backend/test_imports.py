"""
Test script to verify all imports are working correctly.
Run this before starting the server to catch any import errors.
"""

import sys
import traceback

def test_imports():
    """Test all module imports."""
    errors = []

    print("🔍 Testing imports...\n")

    # Test 1: Utils
    try:
        from utils import adk_helpers
        print("✅ utils.adk_helpers")
    except Exception as e:
        errors.append(("utils.adk_helpers", e))
        print(f"❌ utils.adk_helpers: {e}")

    # Test 2: Master Agent
    try:
        from agents import master_agent
        print("✅ agents.master_agent")
    except Exception as e:
        errors.append(("agents.master_agent", e))
        print(f"❌ agents.master_agent: {e}")

    # Test 3: Sales Agent
    try:
        from agents import sales_engagement_agent
        print("✅ agents.sales_engagement_agent")
    except Exception as e:
        errors.append(("agents.sales_engagement_agent", e))
        print(f"❌ agents.sales_engagement_agent: {e}")

    # Test 4: KYC Agent
    try:
        from agents import kyc_agent
        print("✅ agents.kyc_agent")
    except Exception as e:
        errors.append(("agents.kyc_agent", e))
        print(f"❌ agents.kyc_agent: {e}")

    # Test 5: Underwriting Agent
    try:
        from agents import underwriting_agent
        print("✅ agents.underwriting_agent")
    except Exception as e:
        errors.append(("agents.underwriting_agent", e))
        print(f"❌ agents.underwriting_agent: {e}")

    # Test 6: Decision Agent
    try:
        from agents import decision_agent
        print("✅ agents.decision_agent")
    except Exception as e:
        errors.append(("agents.decision_agent", e))
        print(f"❌ agents.decision_agent: {e}")

    # Test 7: Sanction Agent
    try:
        from agents import sanction_agent
        print("✅ agents.sanction_agent")
    except Exception as e:
        errors.append(("agents.sanction_agent", e))
        print(f"❌ agents.sanction_agent: {e}")

    # Test 8: LOS Agent
    try:
        from agents import los_agent
        print("✅ agents.los_agent")
    except Exception as e:
        errors.append(("agents.los_agent", e))
        print(f"❌ agents.los_agent: {e}")

    # Test 9: FastAPI App
    try:
        import app
        print("✅ app")
    except Exception as e:
        errors.append(("app", e))
        print(f"❌ app: {e}")

    print("\n" + "="*50)

    if errors:
        print(f"\n❌ {len(errors)} import error(s) found:\n")
        for module, error in errors:
            print(f"Module: {module}")
            print(f"Error: {error}\n")
        return False
    else:
        print("\n✅ All imports successful!")
        print("\n🎉 Backend is ready to run!")
        print("\nNext steps:")
        print("1. Ensure .env file has your ANTHROPIC_API_KEY")
        print("2. Run: uvicorn app:app --reload")
        print("3. Access: http://localhost:8000")
        return True


if __name__ == "__main__":
    success = test_imports()
    sys.exit(0 if success else 1)
