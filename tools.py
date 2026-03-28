import logging
from livekit import agents, api
from livekit.agents import llm
from typing import Optional

logger = logging.getLogger("antigravity-tools")


class AgentTools(llm.ToolContext):
    """LLM function tools for the voice agent — booking, transfer, end call."""

    def __init__(self, ctx: agents.JobContext, phone_number: str = None, sip_domain: str = None):
        super().__init__(tools=[])
        self.ctx = ctx
        self.phone_number = phone_number
        self.sip_domain = sip_domain
        self.booking_data = None
        self.call_ended = False

    @llm.function_tool(description="Save an appointment booking when the caller wants to schedule a visit. Collect all details before calling this.")
    async def save_booking(
        self,
        caller_name: str,
        caller_phone: str,
        preferred_date: str,
        preferred_time: str,
        service: str,
        notes: Optional[str] = None,
    ):
        """
        Save a booking/appointment request captured during the call.

        Args:
            caller_name: Name of the caller
            caller_phone: Phone number of the caller
            preferred_date: Preferred appointment date
            preferred_time: Preferred appointment time
            service: Service requested
            notes: Any additional notes
        """
        self.booking_data = {
            "caller_name": caller_name,
            "caller_phone": caller_phone,
            "preferred_date": preferred_date,
            "preferred_time": preferred_time,
            "service": service,
            "notes": notes or "",
        }
        logger.info(f"Booking saved: {self.booking_data}")
        return f"Appointment noted for {caller_name} on {preferred_date} at {preferred_time} for {service}. Confirm this to the caller."

    @llm.function_tool(description="Transfer the call to a human agent or another phone number when the caller asks to speak to a person.")
    async def transfer_call(self, reason: str, destination: Optional[str] = None):
        """
        Transfer the call to a human.

        Args:
            reason: Why the caller wants to be transferred
            destination: Phone number to transfer to (optional — uses default if not provided)
        """
        from config import DEFAULT_TRANSFER_NUMBER

        if destination is None:
            destination = DEFAULT_TRANSFER_NUMBER
            if not destination:
                return "Sorry, no transfer number is configured. Please ask the caller to call back."

        # Build SIP URI
        if "@" not in destination:
            if self.sip_domain:
                clean = destination.replace("tel:", "").replace("sip:", "")
                destination = f"sip:{clean}@{self.sip_domain}"
            else:
                if not destination.startswith("tel:"):
                    destination = f"tel:{destination}"
        elif not destination.startswith("sip:"):
            destination = f"sip:{destination}"

        # Find the participant to transfer
        participant_identity = None
        if self.phone_number:
            participant_identity = f"sip_{self.phone_number}"
        else:
            for p in self.ctx.room.remote_participants.values():
                participant_identity = p.identity
                break

        if not participant_identity:
            logger.error("Could not determine participant identity for transfer")
            return "Transfer failed — could not identify the caller."

        try:
            logger.info(f"Transferring {participant_identity} to {destination} (reason: {reason})")
            await self.ctx.api.sip.transfer_sip_participant(
                api.TransferSIPParticipantRequest(
                    room_name=self.ctx.room.name,
                    participant_identity=participant_identity,
                    transfer_to=destination,
                    play_dialtone=False,
                )
            )
            return "Transfer initiated. Tell the caller they are being connected."
        except Exception as e:
            logger.error(f"Transfer failed: {e}")
            return f"Transfer failed: {e}. Apologize and offer a callback instead."

    @llm.function_tool(description="End the call politely when the conversation is complete and the caller has no more questions.")
    async def end_call(self, summary: str):
        """
        End the call gracefully.

        Args:
            summary: Brief summary of what was discussed
        """
        self.call_ended = True
        logger.info(f"Call ending. Summary: {summary}")
        return "Say goodbye warmly and naturally. The call will end after your response."
