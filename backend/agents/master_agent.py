"""
Master Agent (Orchestrator)

Responsibilities:
- Maintain per-session state (phase, collected data, decision).
- Route incoming user messages to the correct phase's agent.
- Use Google ADK to coordinate agent execution.
- Aggregate responses and send back unified WebSocket payload.
- Manage phase transitions based on agent outputs.
"""

from datetime import datetime
from typing import Dict, Any
import uuid


class MasterAgent:
    """
    Master Agent coordinates all phase agents and manages session state.
    """

    def __init__(self):
        # Initialize all phase agents (lazy loading to avoid circular imports)
        self._sales_agent = None
        self._kyc_agent = None
        self._underwriting_agent = None
        self._decision_agent = None
        self._sanction_agent = None
        self._los_agent = None

        # Session store (in-memory for MVP; can extend to PostgreSQL)
        self.sessions: Dict[str, Dict[str, Any]] = {}

    @property
    def sales_agent(self):
        """Lazy load Sales Engagement Agent."""
        if self._sales_agent is None:
            from .sales_engagement_agent import SalesEngagementAgent
            self._sales_agent = SalesEngagementAgent()
        return self._sales_agent

    @property
    def kyc_agent(self):
        """Lazy load KYC Verification Agent."""
        if self._kyc_agent is None:
            from .kyc_agent import KYCVerificationAgent
            self._kyc_agent = KYCVerificationAgent()
        return self._kyc_agent

    @property
    def underwriting_agent(self):
        """Lazy load Underwriting & Credit Agent."""
        if self._underwriting_agent is None:
            from .underwriting_agent import UnderwritingCreditAgent
            self._underwriting_agent = UnderwritingCreditAgent()
        return self._underwriting_agent

    @property
    def decision_agent(self):
        """Lazy load Decision / Policy Agent."""
        if self._decision_agent is None:
            from .decision_agent import DecisionPolicyAgent
            self._decision_agent = DecisionPolicyAgent()
        return self._decision_agent

    @property
    def sanction_agent(self):
        """Lazy load Sanction / Document Agent."""
        if self._sanction_agent is None:
            from .sanction_agent import SanctionDocumentAgent
            self._sanction_agent = SanctionDocumentAgent()
        return self._sanction_agent

    @property
    def los_agent(self):
        """Lazy load LOS Integration Agent."""
        if self._los_agent is None:
            from .los_agent import LOSIntegrationAgent
            self._los_agent = LOSIntegrationAgent()
        return self._los_agent

    def get_or_create_session(self, session_id: str) -> Dict[str, Any]:
        """
        Get existing session or create a new one.

        Args:
            session_id: Unique session identifier

        Returns:
            Session dictionary with state and data
        """
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "id": session_id,
                "phase": "sales",
                "status": "sales_pending",
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "data": {},
                "history": []  # Conversation history for context
            }
        return self.sessions[session_id]

    async def handle_user_message(self, session_id: str, user_message: str) -> Dict[str, Any]:
        """
        Main entry point: route message to correct agent based on phase.
        Returns WebSocket-ready dict.

        Args:
            session_id: Unique session identifier
            user_message: User's message text

        Returns:
            WebSocket-ready response dictionary
        """
        # Load or create session
        session = self.get_or_create_session(session_id)
        current_phase = session["phase"]

        # Add user message to history
        session["history"].append({
            "role": "user",
            "content": user_message,
            "timestamp": datetime.now().isoformat()
        })

        # Route to phase agent
        agent_response = None

        try:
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
                    "message": "Your loan application is complete! Our team will contact you shortly for final steps.",
                    "phase": "done",
                    "status": "los_complete",
                    "agent": "System",
                    "subagent": "None",
                    "session_updates": {},
                    "transition_to_phase": None
                }

            else:
                # Unknown phase, reset to sales
                agent_response = {
                    "message": "I'm sorry, something went wrong. Let's start over.",
                    "phase": "sales",
                    "status": "sales_pending",
                    "agent": "System",
                    "subagent": "None",
                    "session_updates": {},
                    "transition_to_phase": "sales"
                }

        except Exception as e:
            print(f"❌ Error in agent processing: {e}")
            import traceback
            traceback.print_exc()

            agent_response = {
                "message": "I apologize, but I encountered an error. Let me try again.",
                "phase": current_phase,
                "status": session.get("status", "pending"),
                "agent": "System",
                "subagent": "Error Handler",
                "session_updates": {},
                "transition_to_phase": None
            }

        # Update session with agent's collected data
        if agent_response and "session_updates" in agent_response:
            for key, value in agent_response["session_updates"].items():
                if isinstance(value, dict) and key in session["data"] and isinstance(session["data"][key], dict):
                    # Merge dictionaries
                    session["data"][key].update(value)
                else:
                    session["data"][key] = value

        # Check for phase transition
        if agent_response and agent_response.get("transition_to_phase"):
            new_phase = agent_response["transition_to_phase"]
            session["phase"] = new_phase
            session["updated_at"] = datetime.now().isoformat()

            # Update status based on new phase
            phase_status_map = {
                "sales": "sales_pending",
                "kyc": "kyc_pending",
                "underwriting": "credit_pending",
                "decision": "decision_made",
                "sanction": "sanction_pending",
                "los": "los_pending",
                "done": "los_complete"
            }
            session["status"] = phase_status_map.get(new_phase, "pending")

        # Add agent response to history
        session["history"].append({
            "role": "agent",
            "content": agent_response["message"] if agent_response else "Error",
            "agent": agent_response.get("agent", "Unknown") if agent_response else "Unknown",
            "subagent": agent_response.get("subagent", "None") if agent_response else "None",
            "timestamp": datetime.now().isoformat()
        })

        # Save session
        self.sessions[session_id] = session

        # Return WebSocket-ready response
        return {
            "type": "agent_message",
            "content": agent_response["message"] if agent_response else "I'm having trouble processing your request.",
            "phase": session["phase"],
            "status": agent_response.get("status", session["status"]) if agent_response else session["status"],
            "agent": agent_response.get("agent", "System") if agent_response else "System",
            "subagent": agent_response.get("subagent", "None") if agent_response else "None",
            "decision": agent_response.get("decision") if agent_response else None,
            "timestamp": datetime.now().isoformat()
        }

    def get_session(self, session_id: str) -> Dict[str, Any]:
        """
        Get session data.

        Args:
            session_id: Unique session identifier

        Returns:
            Session dictionary or None if not found
        """
        return self.sessions.get(session_id)

    def list_sessions(self) -> list:
        """
        List all sessions.

        Returns:
            List of session summaries
        """
        return [
            {
                "id": s["id"],
                "phase": s["phase"],
                "status": s["status"],
                "created_at": s["created_at"],
                "updated_at": s["updated_at"]
            }
            for s in self.sessions.values()
        ]
