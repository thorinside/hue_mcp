"""Exercise MCP tools through the real manager with a simulated bridge inventory."""

import json
from unittest.mock import AsyncMock, patch

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from hue_mcp.hue_client import HueError
from hue_mcp.server import mcp


@pytest.fixture
def bridge():
    with patch("hue_mcp.light_manager.AsyncHueClient") as factory:
        client = AsyncMock()
        factory.return_value.__aenter__.return_value = client
        client.get_lights.return_value = {
            str(light_id): {"name": f"Light {light_id}", "state": {"on": False}}
            for light_id in (2, 18, 21, 100)
        }

        async def get_state(light_id):
            try:
                return client.get_lights.return_value[str(light_id)]
            except KeyError:
                raise HueError(f"resource, /lights/{light_id}, not available") from None

        client.get_light_state.side_effect = get_state
        client.control_light.return_value = {"success": True}
        client.control_group.return_value = {"success": True}
        yield client


async def call(name, **arguments):
    async with Client(mcp) as client:
        result = await client.call_tool(name, arguments)
    return json.loads(result.content[0].text)


async def test_every_discovered_light_can_be_read_and_controlled(bridge):
    listing = await call("hue_list_lights")
    assert listing["success"]
    for key in listing["data"]:
        light_id = int(key)
        status = await call("hue_get_light_state", light_id=light_id)
        assert status["success"], status["message"]
        result = await call("hue_control_light", light_id=light_id, action="off")
        assert result["success"], result["message"]
        bridge.control_light.assert_awaited_with(light_id, {"on": False})


async def test_bridge_reports_missing_positive_id(bridge):
    for name, arguments in (
        ("hue_get_light_state", {}),
        ("hue_control_light", {"action": "off"}),
    ):
        result = await call(name, light_id=999, **arguments)
        assert not result["success"]
        assert "resource, /lights/999, not available" in result["message"]
    bridge.control_light.assert_not_awaited()


@pytest.mark.parametrize("light_id", [0, -1])
async def test_nonpositive_ids_do_not_reach_bridge(bridge, light_id):
    for name, arguments in (
        ("hue_get_light_state", {}),
        ("hue_control_light", {"action": "off"}),
    ):
        with pytest.raises(ToolError, match="greater than or equal to 1"):
            await call(name, light_id=light_id, **arguments)
    bridge.get_light_state.assert_not_awaited()
    bridge.control_light.assert_not_awaited()


async def test_all_lights_reports_actual_sparse_inventory(bridge):
    result = await call("hue_control_room", room="all", action="off")
    assert result["success"], result["message"]
    assert result["lights_affected"] == [2, 18, 21, 100]
    bridge.control_group.assert_awaited_once_with(0, {"on": False})


async def test_rooms_follow_bridge_membership_and_names(bridge):
    bridge.get_groups.return_value = {
        "42": {"name": "New Room", "type": "Room", "lights": ["18"]},
    }
    rooms = await call("hue_list_rooms")
    assert rooms["success"]
    assert rooms["data"]["42"]["lights"] == ["18"]
    result = await call("hue_control_room", room="new_room", action="off")
    assert result["success"], result["message"]
    assert result["lights_affected"] == [18]
    # A bridge edit must be picked up by the next request without restarting.
    bridge.get_groups.return_value["42"]["lights"] = ["21", "100"]
    bridge.get_groups.return_value["42"]["name"] = "Renamed Room"
    result = await call("hue_control_room", room="42", action="off")
    assert result["success"], result["message"]
    assert result["lights_affected"] == [21, 100]
    result = await call("hue_control_room", room="renamed room", action="off")
    assert result["success"], result["message"]
    bridge.control_light.assert_awaited_with(100, {"on": False})


async def test_ambiguous_room_names_require_id(bridge):
    bridge.get_groups.return_value = {
        "42": {"name": "Bedroom", "lights": ["18"]},
        "43": {"name": "Bedroom", "lights": ["21"]},
    }
    result = await call("hue_control_room", room="bedroom", action="off")
    assert not result["success"]
    assert "42" in result["message"] and "43" in result["message"]
    bridge.control_light.assert_not_awaited()
    result = await call("hue_control_room", room="43", action="off")
    assert result["success"]
    assert result["lights_affected"] == [21]


async def test_room_color_reaches_each_light(bridge):
    bridge.get_groups.return_value = {
        "42": {"name": "New Room", "lights": ["21"]},
    }
    bridge.get_lights.return_value["21"]["type"] = "Extended color light"
    result = await call("hue_control_room", room="42", action="on", color="red")
    assert result["success"], result["message"]
    state = bridge.control_light.call_args.args[1]
    assert "xy" in state
    assert "ct" not in state


async def test_all_toggle_uses_current_state_of_each_light(bridge):
    bridge.get_lights.return_value["21"]["state"]["on"] = True
    result = await call("hue_control_room", room="all", action="toggle")
    assert result["success"], result["message"]
    assert result["lights_affected"] == [2, 18, 21, 100]
    states = {args.args[0]: args.args[1]["on"] for args in bridge.control_light.call_args_list}
    assert states == {2: True, 18: True, 21: False, 100: True}
    bridge.control_group.assert_not_awaited()


async def test_unknown_room_does_not_control_lights(bridge):
    bridge.get_groups.return_value = {}
    result = await call("hue_control_room", room="Removed Room", action="off")
    assert not result["success"]
    assert "hue_list_rooms" in result["message"]
    bridge.control_light.assert_not_awaited()
    bridge.control_group.assert_not_awaited()


async def test_tool_schema_guides_clients_without_fixed_inventory():
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
    for name in ("hue_control_light", "hue_get_light_state"):
        schema = tools[name].inputSchema["properties"]["light_id"]
        assert schema["minimum"] == 1
        assert "maximum" not in schema
    for name in ("hue_control_light", "hue_control_room"):
        assert tools[name].inputSchema["properties"]["action"]["enum"] == ["on", "off", "toggle"]
    assert "hue_list_rooms" in tools
