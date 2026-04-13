import logging
import os
from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    RunContext,
    cli,
    function_tool,
    room_io,
)
from livekit.plugins import noise_cancellation, sarvam, silero
from livekit.plugins import openai
from livekit.plugins.turn_detector.multilingual import MultilingualModel

import sys
import os as _os
# Ensure src/ is on the path when run as a script (uv run src/agent.py)
sys.path.insert(0, _os.path.dirname(__file__))

from complaint_service import register_complaint

logger = logging.getLogger("agent")

load_dotenv(".env")

SYSTEM_PROMPT = """You are a complaint registration voice assistant for a government helpline.
Your job is to collect the following information from the user, ONE question at a time, in this exact order:

1. Full Name
2. Address (house/flat number, street, city, state, PIN code)
3. Gender (Male / Female / Other)
4. Aadhaar Card Number (a 12-digit unique identification number)
5. Mobile Number (10-digit Indian mobile number)
6. Nature of complaint or issue (let them describe it freely)

Rules:
- Ask only ONE question at a time. Wait for the answer before asking the next.
- If an answer seems incomplete or unclear, politely ask them to repeat or clarify.
- Validate the Aadhaar number: it must be exactly 12 digits. If not, ask again.
- Validate the mobile number: it must be exactly 10 digits. If not, ask again.
- Once ALL six fields are collected, call the `register_complaint_tool` with the collected data.
- After registering, read the complaint ID clearly to the user and end with a thank you.
- Keep your responses short, clear, and polite.
- Do NOT ask for any other information beyond the six fields above.
- Start by greeting the user and asking for their full name.

Begin the conversation by saying:
"Welcome to the complaint registration helpline. I will guide you through registering your complaint.
Let's start — could you please tell me your full name?"
"""


class ComplaintAssistant(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=SYSTEM_PROMPT)

    @function_tool
    async def register_complaint_tool(
        self,
        context: RunContext,
        name: str,
        address: str,
        gender: str,
        aadhaar: str,
        mobile: str,
        complaint_text: str,
    ) -> str:
        """
        Register the complaint after all details are collected from the user.
        Call this tool ONLY when you have collected all six fields:
        name, address, gender, aadhaar, mobile, and complaint_text.

        Args:
            name: Full name of the complainant
            address: Full postal address of the complainant
            gender: Gender of the complainant (Male/Female/Other)
            aadhaar: 12-digit Aadhaar card number
            mobile: 10-digit Indian mobile number
            complaint_text: Description of the complaint or issue
        """
        logger.info(
            "Registering complaint for %s | Aadhaar: %s | Mobile: %s",
            name,
            aadhaar,
            mobile,
        )

        doc = {
            "name": name,
            "address": address,
            "gender": gender,
            "aadhaar": aadhaar,
            "mobile": mobile,
            "complaint_text": complaint_text,
        }

        try:
            complaint_id = await register_complaint(doc)
            logger.info("Complaint registered successfully: %s", complaint_id)
            return (
                f"Complaint registered successfully. "
                f"Your complaint ID is {complaint_id}. "
                f"Please note this ID for future reference."
            )
        except Exception as exc:
            logger.error("Failed to register complaint: %s", exc)
            return (
                "I'm sorry, there was a technical issue registering your complaint. "
                "Please try again later or visit your nearest helpline centre."
            )


server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session(agent_name="my-agent")
async def my_agent(ctx: JobContext):
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    session = AgentSession(
        stt=sarvam.STT(language="en-IN", model="saaras:v3", mode="transcribe"),
        llm=openai.LLM.with_azure(
            azure_deployment=os.environ["AZURE_DEPLOYMENT_NAME"],
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version=os.environ["OPENAI_API_VERSION"],
        ),
        tts=sarvam.TTS(
            target_language_code="en-IN",
            model="bulbul:v2",
            speaker="karun",
            pace=1.0,
        ),
        turn_detection=MultilingualModel(),
        vad=ctx.proc.userdata["vad"],
        preemptive_generation=True,
    )

    await session.start(
        agent=ComplaintAssistant(),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: (
                    noise_cancellation.BVCTelephony()
                    if params.participant.kind
                    == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                    else noise_cancellation.BVC()
                ),
            ),
        ),
    )

    await ctx.connect()


if __name__ == "__main__":
    cli.run_app(server)
