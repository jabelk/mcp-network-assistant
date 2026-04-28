"""Unit tests for device status determination logic."""

import pytest


class TestStatusThresholds:
    """Tests for status threshold logic (up/warning/down)."""

    def test_determine_status_up_low_cpu(self):
        """Test status is 'up' when CPU is below 70%."""
        from network_assistant import determine_status

        assert determine_status(cpu_percent=32, reachable=True) == "up"
        assert determine_status(cpu_percent=0, reachable=True) == "up"
        assert determine_status(cpu_percent=69, reachable=True) == "up"

    def test_determine_status_warning_high_cpu(self):
        """Test status is 'warning' when CPU is 70% or above."""
        from network_assistant import determine_status

        assert determine_status(cpu_percent=70, reachable=True) == "warning"
        assert determine_status(cpu_percent=75, reachable=True) == "warning"
        assert determine_status(cpu_percent=99, reachable=True) == "warning"

    def test_determine_status_down_unreachable(self):
        """Test status is 'down' when device is unreachable."""
        from network_assistant import determine_status

        assert determine_status(cpu_percent=None, reachable=False) == "down"
        assert determine_status(cpu_percent=50, reachable=False) == "down"

    def test_determine_status_boundary_at_70(self):
        """Test exact boundary at 70% threshold."""
        from network_assistant import determine_status

        # 69% should be up
        assert determine_status(cpu_percent=69, reachable=True) == "up"
        # 70% should be warning
        assert determine_status(cpu_percent=70, reachable=True) == "warning"


class TestConnectionTimeout:
    """Tests for connection timeout handling."""

    def test_connection_timeout_returns_down_status(self):
        """Test that connection timeout results in 'down' status."""
        from network_assistant import handle_connection_error
        from netmiko.exceptions import NetmikoTimeoutException

        error = NetmikoTimeoutException("Connection timed out")
        result = handle_connection_error(error)

        assert result["status"] == "down"
        assert result["cpu_usage"] == "N/A"
        assert "timeout" in result["error"].lower()

    def test_auth_failure_returns_down_status(self):
        """Test that authentication failure results in 'down' status."""
        from network_assistant import handle_connection_error
        from netmiko.exceptions import NetmikoAuthenticationException

        error = NetmikoAuthenticationException("Authentication failed")
        result = handle_connection_error(error)

        assert result["status"] == "down"
        assert result["cpu_usage"] == "N/A"
        assert "auth" in result["error"].lower()

    def test_generic_error_returns_down_status(self):
        """Test that generic connection errors result in 'down' status."""
        from network_assistant import handle_connection_error

        error = Exception("Unknown connection error")
        result = handle_connection_error(error)

        assert result["status"] == "down"
        assert result["cpu_usage"] == "N/A"
        assert "error" in result
