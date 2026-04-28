"""Shared pytest fixtures for MCP Network Assistant tests."""

import pytest
import os


# --------------------------------------------------
# Sample CLI Output Fixtures
# --------------------------------------------------

@pytest.fixture
def sample_cpu_output_ios():
    """Sample 'show processes cpu' output from IOS/IOS-XE device."""
    return """CPU utilization for five seconds: 32%/0%; one minute: 28%; five minutes: 25%
 PID Runtime(ms)     Invoked      uSecs   5Sec   1Min   5Min TTY Process
   1           0           2          0  0.00%  0.00%  0.00%   0 Chunk Manager
   2        1234        5678        217  0.15%  0.12%  0.10%   0 Load Meter"""


@pytest.fixture
def sample_cpu_output_high():
    """Sample CPU output showing high utilization (warning threshold)."""
    return """CPU utilization for five seconds: 75%/5%; one minute: 72%; five minutes: 70%
 PID Runtime(ms)     Invoked      uSecs   5Sec   1Min   5Min TTY Process
   1           0           2          0  0.00%  0.00%  0.00%   0 Chunk Manager"""


@pytest.fixture
def sample_cpu_output_nxos():
    """Sample 'show processes cpu' output from NX-OS device."""
    return """CPU utilization for five seconds: 45%/3%; one minute: 42%; five minutes: 40%"""


@pytest.fixture
def sample_show_run_ospf():
    """Sample 'show run' output with OSPF configuration."""
    return """!
router ospf 1
 no log-adjacency-changes
 network 172.16.252.0 0.0.3.255 area 0
!
ip forward-protocol nd
no ip http server
ip http secure-server
!
line vty 0 4
 transport input ssh
!"""


@pytest.fixture
def sample_show_run_bgp():
    """Sample 'show run' output with BGP configuration."""
    return """!
router bgp 65001
 bgp log-neighbor-changes
 neighbor 192.168.1.1 remote-as 65002
!
line vty 0 4
 transport input telnet ssh
!"""


@pytest.fixture
def sample_show_run_security():
    """Sample 'show run' output with security settings."""
    return """!
ip ssh version 2
ip ssh time-out 60
!
line vty 0 4
 exec-timeout 720 0
 password cisco
 login local
 transport input ssh
!"""


# --------------------------------------------------
# Device Inventory Fixtures
# --------------------------------------------------

@pytest.fixture
def sample_inventory_yaml():
    """Sample YAML inventory content."""
    return """
environments:
  devnet-sandbox:
    devices:
      dist-rtr01:
        host: "10.10.20.175"
        device_type: "cisco_xe"
        username: "${DEVICE_USERNAME}"
        password: "${DEVICE_PASSWORD}"
      core-rtr01:
        host: "10.10.20.173"
        device_type: "cisco_xr"
        username: "${DEVICE_USERNAME}"
        password: "${DEVICE_PASSWORD}"

  production:
    devices:
      prod-rtr01:
        host: "192.168.1.1"
        device_type: "cisco_xe"
        username: "${PROD_USERNAME}"
        password: "${PROD_PASSWORD}"

active_environment: devnet-sandbox
"""


@pytest.fixture
def sample_inventory_dict():
    """Sample inventory as Python dict (after YAML parsing)."""
    return {
        "environments": {
            "devnet-sandbox": {
                "devices": {
                    "dist-rtr01": {
                        "host": "10.10.20.175",
                        "device_type": "cisco_xe",
                        "username": "${DEVICE_USERNAME}",
                        "password": "${DEVICE_PASSWORD}",
                    },
                    "core-rtr01": {
                        "host": "10.10.20.173",
                        "device_type": "cisco_xr",
                        "username": "${DEVICE_USERNAME}",
                        "password": "${DEVICE_PASSWORD}",
                    },
                }
            }
        },
        "active_environment": "devnet-sandbox",
    }


# --------------------------------------------------
# Environment Variable Fixtures
# --------------------------------------------------

@pytest.fixture
def mock_env_vars(monkeypatch):
    """Set mock environment variables for testing."""
    monkeypatch.setenv("DEVICE_USERNAME", "cisco")
    monkeypatch.setenv("DEVICE_PASSWORD", "cisco")
    monkeypatch.setenv("PROD_USERNAME", "admin")
    monkeypatch.setenv("PROD_PASSWORD", "secret123")


@pytest.fixture
def clear_env_vars(monkeypatch):
    """Clear device-related environment variables."""
    monkeypatch.delenv("DEVICE_USERNAME", raising=False)
    monkeypatch.delenv("DEVICE_PASSWORD", raising=False)


# --------------------------------------------------
# Integration Test Markers
# --------------------------------------------------

def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests (require VPN)"
    )
