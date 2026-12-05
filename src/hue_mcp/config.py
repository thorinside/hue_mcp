"""Configuration management for Hue MCP server."""

import ipaddress
import os

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator

load_dotenv()


class HueConfig(BaseModel):
    """Configuration for Hue bridge connection."""

    model_config = ConfigDict(hide_input_in_errors=True)

    bridge_ip: str = Field(description="IP address of the Hue bridge")
    username: str = Field(description="Hue bridge application key", repr=False)
    log_level: str = Field(default="INFO", description="Logging level")
    timeout_connect: float = Field(
        default=5.0, ge=1.0, le=30.0, description="Connection timeout in seconds"
    )
    timeout_read: float = Field(
        default=10.0, ge=1.0, le=60.0, description="Read timeout in seconds"
    )
    max_connections: int = Field(
        default=10, ge=1, le=50, description="Maximum HTTP connections"
    )
    max_keepalive_connections: int = Field(
        default=5, ge=1, le=20, description="Maximum keepalive connections"
    )
    light_rate_limit: int = Field(
        default=10, ge=1, le=100, description="Light operations per second"
    )
    group_rate_limit: float = Field(
        default=1.0, ge=0.1, le=10.0, description="Group operations per second"
    )

    @field_validator("bridge_ip")
    @classmethod
    def validate_ip(cls, v):
        """Validate IP address format."""
        try:
            ipaddress.ip_address(v)
            return v
        except ValueError as e:
            raise ValueError(f"Invalid IP address: {v}") from e

    @field_validator("username")
    @classmethod
    def validate_username(cls, v):
        """Validate username format."""
        if len(v) < 10 or v in {"INSERT_USERNAME_HERE", "your_username_here"}:
            raise ValueError(
                "HUE_USERNAME must be a Hue Bridge application key of at least 10 characters"
            )
        return v

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of: {valid_levels}")
        return v.upper()

    @classmethod
    def from_env(cls) -> "HueConfig":
        """Create configuration from environment variables."""
        required = {
            name: os.getenv(name, "").strip()
            for name in ("HUE_BRIDGE_IP", "HUE_USERNAME")
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise RuntimeError(
                f"Missing Hue configuration: {', '.join(missing)}. "
                "Set the variables in your environment or local .env file."
            )
        return cls(
            bridge_ip=required["HUE_BRIDGE_IP"],
            username=required["HUE_USERNAME"],
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            timeout_connect=float(os.getenv("HUE_TIMEOUT_CONNECT", "5.0")),
            timeout_read=float(os.getenv("HUE_TIMEOUT_READ", "10.0")),
            max_connections=int(os.getenv("HUE_MAX_CONNECTIONS", "10")),
            max_keepalive_connections=int(os.getenv("HUE_MAX_KEEPALIVE", "5")),
            light_rate_limit=int(os.getenv("HUE_LIGHT_RATE_LIMIT", "10")),
            group_rate_limit=float(os.getenv("HUE_GROUP_RATE_LIMIT", "1.0")),
        )

    @property
    def base_url(self) -> str:
        """Get the base URL for Hue API."""
        return f"http://{self.bridge_ip}/api/{self.username}"


# Global configuration instance
config = HueConfig.from_env()


# Constants from PRD
HUE_BRIDGE_IP = config.bridge_ip
HUE_USERNAME = config.username
HUE_BASE_URL = config.base_url
