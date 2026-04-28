"""Integration tests for live device connectivity.

These tests require VPN connection to DevNet Sandbox.
Skip with: pytest tests/unit/ -v --ignore=tests/integration/
"""

import pytest
import os


# Skip all tests in this module if not connected to sandbox
pytestmark = pytest.mark.integration


def has_vpn_connection():
    """Check if we can reach the sandbox network."""
    import socket
    try:
        socket.create_connection(("10.10.20.175", 22), timeout=5)
        return True
    except (socket.timeout, OSError):
        return False


def has_credentials():
    """Check if device credentials are set."""
    return os.environ.get("DEVICE_USERNAME") and os.environ.get("DEVICE_PASSWORD")


@pytest.fixture
def skip_without_vpn():
    """Skip test if VPN is not connected."""
    if not has_vpn_connection():
        pytest.skip("VPN not connected to DevNet Sandbox")


@pytest.fixture
def skip_without_credentials():
    """Skip test if credentials are not set."""
    if not has_credentials():
        pytest.skip("DEVICE_USERNAME and DEVICE_PASSWORD not set")


class TestGetDeviceStatusIntegration:
    """Integration tests for get_device_status MCP tool."""

    @pytest.mark.asyncio
    async def test_get_device_status_real_device(self, skip_without_vpn, skip_without_credentials):
        """Test querying real device status via MCP tool."""
        from network_assistant import get_device_status

        result = await get_device_status("dist-rtr01")

        # Should return a dict with cpu_usage and status
        assert isinstance(result, dict)
        assert "cpu_usage" in result
        assert "status" in result
        assert result["status"] in ["up", "warning", "down"]

    @pytest.mark.asyncio
    async def test_get_device_status_unknown_device(self, skip_without_vpn, skip_without_credentials):
        """Test querying unknown device returns error message."""
        from network_assistant import get_device_status

        result = await get_device_status("nonexistent-device")

        # Should return error string for unknown device
        assert isinstance(result, str)
        assert "No status found" in result or "not found" in result.lower()


class TestGetNetworkStandardsIntegration:
    """Integration tests for get_network_standards MCP tool."""

    @pytest.mark.asyncio
    async def test_get_network_standards_real_devices(self, skip_without_vpn, skip_without_credentials):
        """Test querying real network standards via MCP tool."""
        from network_assistant import get_network_standards

        result = await get_network_standards()

        # Should return a dict with expected fields
        assert isinstance(result, dict)
        assert "routing_protocols" in result
        assert "security_policies" in result
        assert isinstance(result["routing_protocols"], list)


class TestListDevicesIntegration:
    """Integration tests for list_devices MCP tool."""

    @pytest.mark.asyncio
    async def test_list_devices_returns_inventory(self, skip_without_vpn, skip_without_credentials):
        """Test listing devices from inventory."""
        from network_assistant import list_devices

        result = await list_devices()

        # Should return a dict of devices
        assert isinstance(result, dict)
        # Should have at least one device if inventory is configured
        if result:
            first_device = list(result.values())[0]
            assert "host" in first_device
            assert "device_type" in first_device
