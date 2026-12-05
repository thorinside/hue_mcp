"""MCP tools for individual light control."""

import logging
from typing import Annotated, Literal, Optional

from pydantic import Field, ValidationError

from ..hue_client import HueError
from ..light_manager import HueResponse, LightControlRequest, LightManager

# Import the shared MCP instance
from ..mcp_instance import mcp

logger = logging.getLogger(__name__)


@mcp.tool()
async def hue_control_light(
    light_id: Annotated[int, Field(ge=1)],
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
    Set one light's power, brightness, or color using its current bridge ID.

    Discover IDs with hue_list_lights; IDs have no fixed upper limit. Use "on"
    to apply brightness/color settings, "off" to turn off, or "toggle" to invert
    the current power state. Settings apply only when the resulting state is on.

    Args:
        light_id: Positive light ID from hue_list_lights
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
        JSON string with operation result
    """
    try:
        # Input validation with Pydantic
        request = LightControlRequest(
            light_id=light_id,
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
        result = await manager.control_light(request)

        logger.info(f"Light control tool executed: light {light_id} {action}")

        return result.model_dump_json()

    except ValidationError as e:
        error_response = HueResponse(
            success=False,
            message=f"Invalid parameters: {e}",
            data={"validation_errors": e.errors()},
        )
        return error_response.model_dump_json()

    except HueError as e:
        error_response = HueResponse(
            success=False, message=str(e), data={"error_type": type(e).__name__}
        )
        return error_response.model_dump_json()

    except Exception as e:
        logger.error(f"Unexpected error in hue_control_light: {e}")
        error_response = HueResponse(
            success=False,
            message="An unexpected error occurred",
            data={"error_type": "UnexpectedError"},
        )
        return error_response.model_dump_json()


@mcp.tool()
async def hue_get_light_state(light_id: Annotated[int, Field(ge=1)]) -> str:
    """
    Read one light's name, capabilities, reachability, and current state.

    Use an ID returned by hue_list_lights. This does not change the light.
    The bridge reports an error if that ID no longer exists.

    Args:
        light_id: Positive light ID from hue_list_lights

    Returns:
        JSON string with light state information
    """
    try:
        # Validate light ID
        if not isinstance(light_id, int) or isinstance(light_id, bool) or light_id < 1:
            raise ValueError(
                f"Light ID must be a positive integer, got {light_id}"
            )

        # Business logic delegation to manager
        manager = LightManager()
        result = await manager.get_light_status(light_id)

        logger.info(f"Light state query executed: light {light_id}")

        return result.model_dump_json()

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
        logger.error(f"Unexpected error in hue_get_light_state: {e}")
        error_response = HueResponse(
            success=False,
            message="An unexpected error occurred",
            data={"error_type": "UnexpectedError"},
        )
        return error_response.model_dump_json()
