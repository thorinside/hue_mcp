"""MCP tools for room-based light control with concurrent operations."""

import logging
from typing import Literal, Optional

from pydantic import ValidationError

from ..hue_client import HueError
from ..light_manager import HueResponse, LightManager, RoomControlRequest

# Import the shared MCP instance
from ..mcp_instance import mcp

logger = logging.getLogger(__name__)


@mcp.tool()
async def hue_control_room(
    room: str,
    action: Literal["on", "off", "toggle"],
    brightness: Optional[int] = 200,
    color: Optional[str] = None,
    color_temp: Optional[int] = 366,
    red: Optional[int] = None,
    green: Optional[int] = None,
    blue: Optional[int] = None,
    hue: Optional[int] = None,
    saturation: Optional[int] = None,
) -> str:
    """
    Control the current members of a Hue room, zone, or group.

    Call hue_list_rooms for names and IDs. Prefer a group ID if names repeat.
    Names ignore case and accept underscores for spaces. "all" or "0" targets
    every light on the bridge. Membership is refreshed on each request.
    "toggle" inverts each light individually. Color/brightness apply when on.

    Args:
        room: Current bridge room/group name or ID from hue_list_rooms; "all" for every light
        action: "on", "off", or "toggle"
        brightness: Brightness level (1-254), default 200
        color: Color as a CSS name ("red", "cornflowerblue") or hex string ("#ff0000").
               This is the easiest way to set color. Takes priority over red/green/blue.
        color_temp: Color temperature in mireds (154=cool white, 500=warm white), default 366.
                    Only used when no color or RGB is specified.
        red: Red component (0-255) — use `color` instead when possible
        green: Green component (0-255) — use `color` instead when possible
        blue: Blue component (0-255) — use `color` instead when possible
        hue: Hue value (0-65535) for HSB color
        saturation: Saturation (0-254) for HSB color

    Returns:
        JSON string with operation result and lights affected
    """
    try:
        # Input validation with Pydantic
        request = RoomControlRequest(
            room=room,
            action=action,
            brightness=brightness,
            color=color,
            color_temp=color_temp,
            red=red,
            green=green,
            blue=blue,
            hue=hue,
            saturation=saturation,
        )

        # Business logic delegation to manager
        manager = LightManager()
        result = await manager.control_room(request)

        lights_count = len(result.lights_affected or [])
        logger.info(
            f"Room control tool executed: {room} ({lights_count} lights) {action}"
        )

        return result.model_dump_json()

    except ValidationError as e:
        error_response = HueResponse(
            success=False,
            message=f"Invalid parameters: {e}",
            data={"validation_errors": e.errors()},
        )
        return error_response.model_dump_json()

    except ValueError as e:
        error_response = HueResponse(
            success=False, message=str(e), data={"error_type": "ValidationError"}
        )
        return error_response.model_dump_json()

    except HueError as e:
        error_response = HueResponse(
            success=False, message=str(e), data={"error_type": type(e).__name__}
        )
        return error_response.model_dump_json()

    except Exception as e:
        logger.error(f"Unexpected error in hue_control_room: {e}")
        error_response = HueResponse(
            success=False,
            message="An unexpected error occurred",
            data={"error_type": "UnexpectedError"},
        )
        return error_response.model_dump_json()
