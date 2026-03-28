"""
Create an inbound SIP trunk in LiveKit for receiving calls from Vobiz.

Run this ONCE after setting up your Vobiz account:
  python create_inbound_trunk.py

Then configure Vobiz to forward inbound calls to the LiveKit SIP URI shown in output.
"""
import asyncio
import os
import certifi

os.environ["SSL_CERT_FILE"] = certifi.where()

from dotenv import load_dotenv
from livekit import api
from livekit.protocol.sip import (
    CreateSIPInboundTrunkRequest,
    SIPInboundTrunkInfo,
    CreateSIPDispatchRuleRequest,
    SIPDispatchRule,
    SIPDispatchRuleIndividual,
)

load_dotenv(".env")


async def main():
    url = os.getenv("LIVEKIT_URL")
    key = os.getenv("LIVEKIT_API_KEY")
    secret = os.getenv("LIVEKIT_API_SECRET")
    inbound_number = os.getenv("VOBIZ_INBOUND_NUMBER")

    if not (url and key and secret):
        print("Error: Missing LiveKit credentials in .env")
        return

    lkapi = api.LiveKitAPI(url=url, api_key=key, api_secret=secret)

    try:
        # Step 1: Create inbound trunk
        print("Creating inbound SIP trunk...")
        trunk_info = SIPInboundTrunkInfo(
            name="Vobiz Inbound",
            numbers=[inbound_number] if inbound_number else [],
            allowed_addresses=[],  # Allow all (or restrict to Vobiz IPs)
        )
        trunk = await lkapi.sip.create_inbound_trunk(
            CreateSIPInboundTrunkRequest(trunk=trunk_info)
        )
        trunk_id = trunk.sip_trunk_id
        print(f"\nInbound Trunk Created!")
        print(f"  Trunk ID: {trunk_id}")
        print(f"  Numbers: {trunk.numbers}")

        # Step 2: Create dispatch rule — auto-spawn agent on inbound calls
        print("\nCreating dispatch rule...")
        dispatch_rule = await lkapi.sip.create_dispatch_rule(
            CreateSIPDispatchRuleRequest(
                rule=SIPDispatchRule(
                    dispatch_rule_individual=SIPDispatchRuleIndividual(
                        room_prefix="call-inbound-",
                    ),
                ),
                trunk_ids=[trunk_id],
                name="Antigravity Inbound",
            )
        )
        print(f"  Dispatch Rule ID: {dispatch_rule.sip_dispatch_rule_id}")

        # Step 3: Show configuration instructions
        print("\n" + "=" * 60)
        print("SETUP COMPLETE!")
        print("=" * 60)
        print(f"\n1. Add this to your .env:")
        print(f"   VOBIZ_INBOUND_TRUNK_ID={trunk_id}")
        print(f"\n2. Get your LiveKit SIP URI from:")
        print(f"   LiveKit Dashboard → Settings → Project → SIP URI")
        print(f"\n3. Configure Vobiz inbound destination:")
        print(f"   - Go to Vobiz Console → SIP Trunk → Inbound")
        print(f"   - Set inbound_destination to your LiveKit SIP URI")
        print(f"   - IMPORTANT: Remove the 'sip:' prefix!")
        print(f"\n4. Start the agent:")
        print(f"   python agent.py start")
        print(f"\n5. Call your +91 number — the agent should answer!")

    except Exception as e:
        print(f"\nError: {e}")
    finally:
        await lkapi.aclose()


if __name__ == "__main__":
    asyncio.run(main())
