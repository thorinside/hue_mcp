"""Light control manager with room mappings and business logic."""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from .hue_client import AsyncHueClient, HueValidationError

logger = logging.getLogger(__name__)

# Standard CSS named colors → (R, G, B)
_CSS_COLORS: Dict[str, Tuple[int, int, int]] = {
    "aliceblue": (240, 248, 255), "antiquewhite": (250, 235, 215),
    "aqua": (0, 255, 255), "aquamarine": (127, 255, 212),
    "azure": (240, 255, 255), "beige": (245, 245, 220),
    "bisque": (255, 228, 196), "black": (0, 0, 0),
    "blanchedalmond": (255, 235, 205), "blue": (0, 0, 255),
    "blueviolet": (138, 43, 226), "brown": (165, 42, 42),
    "burlywood": (222, 184, 135), "cadetblue": (95, 158, 160),
    "chartreuse": (127, 255, 0), "chocolate": (210, 105, 30),
    "coral": (255, 127, 80), "cornflowerblue": (100, 149, 237),
    "cornsilk": (255, 248, 220), "crimson": (220, 20, 60),
    "cyan": (0, 255, 255), "darkblue": (0, 0, 139),
    "darkcyan": (0, 139, 139), "darkgoldenrod": (184, 134, 11),
    "darkgray": (169, 169, 169), "darkgreen": (0, 100, 0),
    "darkgrey": (169, 169, 169), "darkkhaki": (189, 183, 107),
    "darkmagenta": (139, 0, 139), "darkolivegreen": (85, 107, 47),
    "darkorange": (255, 140, 0), "darkorchid": (153, 50, 204),
    "darkred": (139, 0, 0), "darksalmon": (233, 150, 122),
    "darkseagreen": (143, 188, 143), "darkslateblue": (72, 61, 139),
    "darkslategray": (47, 79, 79), "darkslategrey": (47, 79, 79),
    "darkturquoise": (0, 206, 209), "darkviolet": (148, 0, 211),
    "deeppink": (255, 20, 147), "deepskyblue": (0, 191, 255),
    "dimgray": (105, 105, 105), "dimgrey": (105, 105, 105),
    "dodgerblue": (30, 144, 255), "firebrick": (178, 34, 34),
    "floralwhite": (255, 250, 240), "forestgreen": (34, 139, 34),
    "fuchsia": (255, 0, 255), "gainsboro": (220, 220, 220),
    "ghostwhite": (248, 248, 255), "gold": (255, 215, 0),
    "goldenrod": (218, 165, 32), "gray": (128, 128, 128),
    "green": (0, 128, 0), "greenyellow": (173, 255, 47),
    "grey": (128, 128, 128), "honeydew": (240, 255, 240),
    "hotpink": (255, 105, 180), "indianred": (205, 92, 92),
    "indigo": (75, 0, 130), "ivory": (255, 255, 240),
    "khaki": (240, 230, 140), "lavender": (230, 230, 250),
    "lavenderblush": (255, 240, 245), "lawngreen": (124, 252, 0),
    "lemonchiffon": (255, 250, 205), "lightblue": (173, 216, 230),
    "lightcoral": (240, 128, 128), "lightcyan": (224, 255, 255),
    "lightgoldenrodyellow": (250, 250, 210), "lightgray": (211, 211, 211),
    "lightgreen": (144, 238, 144), "lightgrey": (211, 211, 211),
    "lightpink": (255, 182, 193), "lightsalmon": (255, 160, 122),
    "lightseagreen": (32, 178, 170), "lightskyblue": (135, 206, 250),
    "lightslategray": (119, 136, 153), "lightslategrey": (119, 136, 153),
    "lightsteelblue": (176, 196, 222), "lightyellow": (255, 255, 224),
    "lime": (0, 255, 0), "limegreen": (50, 205, 50),
    "linen": (250, 240, 230), "magenta": (255, 0, 255),
    "maroon": (128, 0, 0), "mediumaquamarine": (102, 205, 170),
    "mediumblue": (0, 0, 205), "mediumorchid": (186, 85, 211),
    "mediumpurple": (147, 112, 219), "mediumseagreen": (60, 179, 113),
    "mediumslateblue": (123, 104, 238), "mediumspringgreen": (0, 250, 154),
    "mediumturquoise": (72, 209, 204), "mediumvioletred": (199, 21, 133),
    "midnightblue": (25, 25, 112), "mintcream": (245, 255, 250),
    "mistyrose": (255, 228, 225), "moccasin": (255, 228, 181),
    "navajowhite": (255, 222, 173), "navy": (0, 0, 128),
    "oldlace": (253, 245, 230), "olive": (128, 128, 0),
    "olivedrab": (107, 142, 35), "orange": (255, 165, 0),
    "orangered": (255, 69, 0), "orchid": (218, 112, 214),
    "palegoldenrod": (238, 232, 170), "palegreen": (152, 251, 152),
    "paleturquoise": (175, 238, 238), "palevioletred": (219, 112, 147),
    "papayawhip": (255, 239, 213), "peachpuff": (255, 218, 185),
    "peru": (205, 133, 63), "pink": (255, 192, 203),
    "plum": (221, 160, 221), "powderblue": (176, 224, 230),
    "purple": (128, 0, 128), "rebeccapurple": (102, 51, 153),
    "red": (255, 0, 0), "rosybrown": (188, 143, 143),
    "royalblue": (65, 105, 225), "saddlebrown": (139, 69, 19),
    "salmon": (250, 128, 114), "sandybrown": (244, 164, 96),
    "seagreen": (46, 139, 87), "seashell": (255, 245, 238),
    "sienna": (160, 82, 45), "silver": (192, 192, 192),
    "skyblue": (135, 206, 235), "slateblue": (106, 90, 205),
    "slategray": (112, 128, 144), "slategrey": (112, 128, 144),
    "snow": (255, 250, 250), "springgreen": (0, 255, 127),
    "steelblue": (70, 130, 180), "tan": (210, 180, 140),
    "teal": (0, 128, 128), "thistle": (216, 191, 216),
    "tomato": (255, 99, 71), "turquoise": (64, 224, 208),
    "violet": (238, 130, 238), "wheat": (245, 222, 179),
    "white": (255, 255, 255), "whitesmoke": (245, 245, 245),
    "yellow": (255, 255, 0), "yellowgreen": (154, 205, 50),
}


def _parse_color_string(color: str) -> Tuple[int, int, int]:
    """Parse a hex color string or CSS color name into (R, G, B).

    Accepts:
        - CSS named colors: "red", "cornflowerblue", etc.
        - 6-digit hex with hash:  "#ff0000"
        - 6-digit hex without:    "ff0000"
        - 3-digit hex with hash:  "#f00"
        - 3-digit hex without:    "f00"
    """
    color = color.strip().lower()

    if color in _CSS_COLORS:
        return _CSS_COLORS[color]

    # Strip leading '#'
    hex_str = color.lstrip("#")

    if len(hex_str) == 3:
        hex_str = hex_str[0] * 2 + hex_str[1] * 2 + hex_str[2] * 2

    if len(hex_str) == 6:
        try:
            r = int(hex_str[0:2], 16)
            g = int(hex_str[2:4], 16)
            b = int(hex_str[4:6], 16)
            return (r, g, b)
        except ValueError:
            pass

    raise ValueError(
        f"Unknown color '{color}'. Use a CSS color name (e.g. 'red', 'cornflowerblue') "
        "or a hex string (e.g. '#ff0000', 'ff0000')."
    )


class LightControlRequest(BaseModel):
    """Request model for individual light control."""

    light_id: int = Field(ge=1, description="Positive light ID returned by hue_list_lights")
    action: str = Field(description="Light action: on, off, toggle")
    brightness: Optional[int] = Field(
        default=200, ge=1, le=254, description="Brightness (1-254)"
    )
    color_temp: Optional[int] = Field(
        default=366, ge=154, le=500, description="Color temperature"
    )
    # Preferred color input: CSS name or hex string
    color: Optional[str] = Field(
        default=None,
        description="Color as CSS name ('red', 'cornflowerblue') or hex ('#ff0000'). Takes priority over red/green/blue.",
    )
    # RGB color support (low-level fallback)
    red: Optional[int] = Field(
        default=None, ge=0, le=255, description="Red component (0-255)"
    )
    green: Optional[int] = Field(
        default=None, ge=0, le=255, description="Green component (0-255)"
    )
    blue: Optional[int] = Field(
        default=None, ge=0, le=255, description="Blue component (0-255)"
    )
    # Hue/Saturation color support
    hue: Optional[int] = Field(
        default=None, ge=0, le=65535, description="Hue (0-65535)"
    )
    saturation: Optional[int] = Field(
        default=None, ge=0, le=254, description="Saturation (0-254)"
    )


class RoomControlRequest(BaseModel):
    """Request model for room control."""

    room: str = Field(description="Room name")
    action: str = Field(description="Room action: on, off, toggle")
    brightness: Optional[int] = Field(
        default=200, ge=1, le=254, description="Brightness (1-254)"
    )
    color_temp: Optional[int] = Field(
        default=366, ge=154, le=500, description="Color temperature"
    )
    # Preferred color input: CSS name or hex string
    color: Optional[str] = Field(
        default=None,
        description="Color as CSS name ('red', 'cornflowerblue') or hex ('#ff0000'). Takes priority over red/green/blue.",
    )
    # RGB color support (low-level fallback)
    red: Optional[int] = Field(
        default=None, ge=0, le=255, description="Red component (0-255)"
    )
    green: Optional[int] = Field(
        default=None, ge=0, le=255, description="Green component (0-255)"
    )
    blue: Optional[int] = Field(
        default=None, ge=0, le=255, description="Blue component (0-255)"
    )
    # Hue/Saturation color support
    hue: Optional[int] = Field(
        default=None, ge=0, le=65535, description="Hue (0-65535)"
    )
    saturation: Optional[int] = Field(
        default=None, ge=0, le=254, description="Saturation (0-254)"
    )


class HueResponse(BaseModel):
    """Standard response model for Hue operations."""

    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    lights_affected: Optional[List[int]] = None


class LightManager:
    """Manager for Hue light control operations."""

    def _validate_light_id(self, light_id: int) -> None:
        """Validate syntax; the bridge determines whether a light exists."""
        if not isinstance(light_id, int) or isinstance(light_id, bool) or light_id < 1:
            raise HueValidationError(f"Light ID must be a positive integer, got {light_id}")

    @staticmethod
    def _normalize_room(room: str) -> str:
        return " ".join(room.replace("_", " ").split()).casefold()

    async def _room_light_ids(self, room: str) -> List[int]:
        """Resolve current membership without retaining a stale local inventory."""
        async with AsyncHueClient() as client:
            if self._normalize_room(room) == "all" or room.strip() == "0":
                return [int(light_id) for light_id in await client.get_lights()]
            groups = await client.get_groups()

        if room.strip() in groups:
            group = groups[room.strip()]
        else:
            matches = [
                group_id for group_id, info in groups.items()
                if self._normalize_room(info.get("name", "")) == self._normalize_room(room)
            ]
            if len(matches) > 1:
                raise HueValidationError(
                    f"Ambiguous room '{room}'. Use a group ID: {', '.join(matches)}"
                )
            if not matches:
                raise HueValidationError(
                    f"Unknown room '{room}'. Use hue_list_rooms for current names and IDs."
                )
            group = groups[matches[0]]
        return list(dict.fromkeys(int(light_id) for light_id in group.get("lights", [])))

    def _supports_color_temp(self, light_info: Dict[str, Any]) -> bool:
        """Check if light supports color temperature."""
        # Check the light type
        light_type = light_info.get("type", "").lower()

        # Common light types that support color temperature
        color_temp_types = [
            "color temperature light",
            "extended color light",
            "color light",
            "tunable white light",
        ]

        # Check if type matches known color temp supporting types
        if any(ct_type in light_type for ct_type in color_temp_types):
            return True

        # Check capabilities if available
        capabilities = light_info.get("capabilities", {})
        control = capabilities.get("control", {})

        # Check if ct (color temperature) is in the control capabilities
        if "ct" in control:
            return True

        return False

    def _supports_color(self, light_info: Dict[str, Any]) -> bool:
        """Check if light supports color (RGB/HSB)."""
        # Check the light type
        light_type = light_info.get("type", "").lower()

        # Common light types that support color
        color_types = [
            "extended color light",
            "color light",
        ]

        # Check if type matches known color supporting types
        if any(color_type in light_type for color_type in color_types):
            return True

        # Check capabilities if available
        capabilities = light_info.get("capabilities", {})
        control = capabilities.get("control", {})

        # Check if xy, hue, or sat are in the control capabilities
        if any(key in control for key in ["xy", "hue", "sat"]):
            return True

        return False

    def _rgb_to_xy(self, red: int, green: int, blue: int) -> tuple[float, float]:
        """Convert RGB values to Hue xy color space."""
        # Normalize RGB values to 0-1
        r = red / 255.0
        g = green / 255.0
        b = blue / 255.0

        # Apply gamma correction
        r = pow((r + 0.055) / 1.055, 2.4) if r > 0.04045 else r / 12.92
        g = pow((g + 0.055) / 1.055, 2.4) if g > 0.04045 else g / 12.92
        b = pow((b + 0.055) / 1.055, 2.4) if b > 0.04045 else b / 12.92

        # Convert to XYZ color space
        X = r * 0.4124564 + g * 0.3575761 + b * 0.1804375
        Y = r * 0.2126729 + g * 0.7151522 + b * 0.0721750
        Z = r * 0.0193339 + g * 0.1191920 + b * 0.9503041

        # Convert to xy chromaticity coordinates
        if (X + Y + Z) == 0:
            return (0.0, 0.0)
        
        x = X / (X + Y + Z)
        y = Y / (X + Y + Z)

        # Ensure values are within Hue's acceptable range
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))

        return (x, y)

    def _build_light_state(
        self,
        action: str,
        brightness: Optional[int] = None,
        color_temp: Optional[int] = None,
        color: Optional[str] = None,
        red: Optional[int] = None,
        green: Optional[int] = None,
        blue: Optional[int] = None,
        hue: Optional[int] = None,
        saturation: Optional[int] = None,
        light_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Build light state dictionary from parameters."""
        # Resolve color string → r/g/b (takes priority over explicit r/g/b)
        if color is not None:
            red, green, blue = _parse_color_string(color)

        state = {}

        if action == "on":
            state["on"] = True
            if brightness is not None:
                state["bri"] = brightness

            # Handle color settings - priority: color/RGB > hue/sat > color_temp
            if light_info is not None and self._supports_color(light_info):
                # RGB color takes priority
                if red is not None and green is not None and blue is not None:
                    x, y = self._rgb_to_xy(red, green, blue)
                    state["xy"] = [x, y]
                # Hue/saturation color
                elif hue is not None and saturation is not None:
                    state["hue"] = hue
                    state["sat"] = saturation
                # Fallback to color temperature if supported
                elif (
                    color_temp is not None
                    and self._supports_color_temp(light_info)
                ):
                    state["ct"] = color_temp
            # Non-color lights can still use color temperature
            elif (
                color_temp is not None
                and light_info is not None
                and self._supports_color_temp(light_info)
            ):
                state["ct"] = color_temp
        elif action == "off":
            state["on"] = False
        elif action == "toggle":
            # For toggle, we'll need to get current state first
            # This will be handled in the control methods
            pass
        else:
            raise HueValidationError(
                f"Invalid action '{action}'. Must be 'on', 'off', or 'toggle'."
            )

        return state

    async def control_light(self, request: LightControlRequest) -> HueResponse:
        """Control individual light."""
        try:
            self._validate_light_id(request.light_id)
            if request.action not in ("on", "off", "toggle"):
                raise HueValidationError(f"Invalid action: {request.action}")

            async with AsyncHueClient() as client:
                # Get light info to determine type and capabilities
                light_info = await client.get_light_state(request.light_id)

                # Handle toggle action - need current state
                if request.action == "toggle":
                    current_on = light_info.get("state", {}).get("on", False)
                    new_action = "off" if current_on else "on"
                    state = self._build_light_state(
                        new_action,
                        request.brightness,
                        request.color_temp,
                        request.color,
                        request.red,
                        request.green,
                        request.blue,
                        request.hue,
                        request.saturation,
                        light_info,
                    )
                else:
                    state = self._build_light_state(
                        request.action,
                        request.brightness,
                        request.color_temp,
                        request.color,
                        request.red,
                        request.green,
                        request.blue,
                        request.hue,
                        request.saturation,
                        light_info,
                    )

                # Execute light control
                result = await client.control_light(request.light_id, state)

                logger.info(
                    f"Successfully controlled light {request.light_id}: {request.action}"
                )

                return HueResponse(
                    success=True,
                    message=f"Light {request.light_id} {request.action} successfully",
                    data=result,
                    lights_affected=[request.light_id],
                )

        except Exception as e:
            logger.error(f"Failed to control light {request.light_id}: {e}")
            return HueResponse(
                success=False, message=str(e), data={"error_type": type(e).__name__}
            )

    async def control_room(self, request: RoomControlRequest) -> HueResponse:
        """Control all lights in a room concurrently."""
        try:
            if request.action not in ("on", "off", "toggle"):
                raise HueValidationError(f"Invalid action: {request.action}")

            all_lights = (
                self._normalize_room(request.room) == "all" or request.room.strip() == "0"
            )
            if all_lights and request.action != "toggle":
                # Use group 0 for all lights (more efficient)
                return await self._control_all_lights_group(request)

            light_ids = await self._room_light_ids(request.room)

            # Control lights concurrently with semaphore to limit concurrent operations
            semaphore = asyncio.Semaphore(5)

            async def control_single_light(light_id: int):
                async with semaphore:
                    try:
                        light_request = LightControlRequest(
                            light_id=light_id,
                            action=request.action,
                            brightness=request.brightness,
                            color_temp=request.color_temp,
                            color=request.color,
                            red=request.red,
                            green=request.green,
                            blue=request.blue,
                            hue=request.hue,
                            saturation=request.saturation,
                        )
                        result = await self.control_light(light_request)
                        return {
                            "light_id": light_id,
                            "result": result,
                            "success": result.success,
                        }
                    except Exception as e:
                        logger.error(f"Failed to control light {light_id}: {e}")
                        return {"light_id": light_id, "error": str(e), "success": False}

            # Execute all operations concurrently
            tasks = [control_single_light(light_id) for light_id in light_ids]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            successful = [
                r for r in results if isinstance(r, dict) and r.get("success", False)
            ]
            failed = [
                r
                for r in results
                if isinstance(r, dict) and not r.get("success", False)
            ]

            success_count = len(successful)
            total_count = len(light_ids)

            logger.info(
                f"Room control completed: {success_count}/{total_count} lights successful"
            )

            return HueResponse(
                success=len(failed) == 0,
                message=f"Controlled {success_count}/{total_count} lights in {request.room}",
                lights_affected=light_ids,
                data={
                    "successful_operations": success_count,
                    "failed_operations": len(failed),
                    "details": results,
                },
            )

        except Exception as e:
            logger.error(f"Failed to control room {request.room}: {e}")
            return HueResponse(
                success=False, message=str(e), data={"error_type": type(e).__name__}
            )

    async def _control_all_lights_group(
        self, request: RoomControlRequest
    ) -> HueResponse:
        """Control all lights using group 0 (more efficient)."""
        try:
            async with AsyncHueClient() as client:
                # Build action for group control
                action = {}

                if request.action == "on":
                    action["on"] = True
                    if request.brightness is not None:
                        action["bri"] = request.brightness

                    # Resolve color string → r/g/b
                    red, green, blue = request.red, request.green, request.blue
                    if request.color is not None:
                        red, green, blue = _parse_color_string(request.color)

                    # Handle color settings - priority: color/RGB > hue/sat > color_temp
                    if red is not None and green is not None and blue is not None:
                        x, y = self._rgb_to_xy(red, green, blue)
                        action["xy"] = [x, y]
                    elif request.hue is not None and request.saturation is not None:
                        action["hue"] = request.hue
                        action["sat"] = request.saturation
                    elif request.color_temp is not None:
                        action["ct"] = request.color_temp
                elif request.action == "off":
                    action["on"] = False

                light_ids = [int(light_id) for light_id in await client.get_lights()]
                result = await client.control_group(0, action)

                logger.info(f"Successfully controlled all lights: {request.action}")

                return HueResponse(
                    success=True,
                    message=f"All lights {request.action} successfully",
                    data=result,
                    lights_affected=light_ids,
                )

        except Exception as e:
            logger.error(f"Failed to control all lights: {e}")
            return HueResponse(
                success=False, message=str(e), data={"error_type": type(e).__name__}
            )

    async def get_light_status(self, light_id: int) -> HueResponse:
        """Get status of a specific light."""
        try:
            self._validate_light_id(light_id)

            async with AsyncHueClient() as client:
                state = await client.get_light_state(light_id)

                return HueResponse(
                    success=True,
                    message=f"Retrieved status for light {light_id}",
                    data=state,
                )

        except Exception as e:
            logger.error(f"Failed to get light {light_id} status: {e}")
            return HueResponse(
                success=False, message=str(e), data={"error_type": type(e).__name__}
            )

    async def list_all_lights(self) -> HueResponse:
        """List all lights and their states."""
        try:
            async with AsyncHueClient() as client:
                lights = await client.get_lights()

                return HueResponse(
                    success=True, message=f"Retrieved {len(lights)} lights", data=lights
                )

        except Exception as e:
            logger.error(f"Failed to list lights: {e}")
            return HueResponse(
                success=False, message=str(e), data={"error_type": type(e).__name__}
            )

    async def list_rooms(self) -> HueResponse:
        """Return all current bridge groups, including rooms and zones."""
        try:
            async with AsyncHueClient() as client:
                groups = await client.get_groups()
            return HueResponse(
                success=True, message=f"Retrieved {len(groups)} rooms and groups", data=groups
            )
        except Exception as e:
            return HueResponse(
                success=False, message=str(e), data={"error_type": type(e).__name__}
            )

    async def discover_bridge(self) -> HueResponse:
        """Test bridge connectivity and get bridge info."""
        try:
            async with AsyncHueClient() as client:
                config_data = await client.get_config()

                bridge_info = {
                    "name": config_data.get("name", "Unknown"),
                    "swversion": config_data.get("swversion", "Unknown"),
                    "apiversion": config_data.get("apiversion", "Unknown"),
                    "mac": config_data.get("mac", "Unknown"),
                    "bridge_id": config_data.get("bridgeid", "Unknown"),
                    "model_id": config_data.get("modelid", "Unknown"),
                }

                return HueResponse(
                    success=True,
                    message="Bridge connection successful",
                    data=bridge_info,
                )

        except Exception as e:
            logger.error(f"Failed to discover bridge: {e}")
            return HueResponse(
                success=False, message=str(e), data={"error_type": type(e).__name__}
            )
