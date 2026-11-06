"""Text CLI (spec §2.2 / Milestone 3).

Text-first interface. All modes eventually use the same downstream pipeline
(process_input), only the transport differs.
"""
from __future__ import annotations

import asyncio
import sys

from core.engine import ObbieEngine
from core.permission_manager import PermissionManager


async def confirm_action(action: dict) -> bool:
    """Blocking confirmation prompt used by the permission manager."""
    try:
        print(f"\nObbie: requested confirmation for '{action.get('intent_id')}' "
              f"(permission level {action.get('permission_level')}).")
        reply = input("Confirm? [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return reply in {"y", "yes"}


async def run_cli() -> int:
    engine = ObbieEngine()
    engine.permissions.set_confirmation_callback(confirm_action)
    try:
        await engine.initialize()
    except Exception as exc:
        print(f"Obbie failed to start: {exc}")
        return 1

    settings = engine.settings
    print(
        f"OBBIE v0.1\n"
        f"Local Assistant Ready\n"
        f"Mode: Text\n"
        f"AI: Unloaded\n"
        f"Memory: {'Available' if engine.memory else 'Disabled'}\n"
        f"(type 'help' for commands, 'exit' to quit)"
    )
    session_conv_id = None
    if engine.memory is not None:
        session_conv_id = await engine.memory.start_conversation(
            engine.conversation.session_id
        )

    exit_code = 0
    try:
        while True:
            try:
                text = input("\nYou: ")
            except (EOFError, KeyboardInterrupt):
                print("\nShutting down.")
                break
            result = await engine.process_input(text)
            print(f"\nObbie: {result.get('message', '(no output)')}")
            for note in engine.drain_notifications():
                print(f"🔔 {note['message']}")
            if session_conv_id and text.strip():
                await engine.memory.add_message(session_conv_id, "user", text)
                await engine.memory.add_message(
                    session_conv_id, "assistant", result.get("message", "")
                )
            if result.get("intent") == "system.shutdown":
                break
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        await engine.shutdown()
    return exit_code
