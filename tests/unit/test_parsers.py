"""Unit tests for CLI output parsing functions."""

import pytest


class TestCPUParsing:
    """Tests for CPU output parsing."""

    def test_parse_cpu_output_ios_normal(self, sample_cpu_output_ios):
        """Test parsing standard IOS/IOS-XE CPU output."""
        from network_assistant import parse_cpu_output

        result = parse_cpu_output(sample_cpu_output_ios, "cisco_xe")
        assert result == 32  # 5-second CPU percentage

    def test_parse_cpu_output_ios_high(self, sample_cpu_output_high):
        """Test parsing high CPU output."""
        from network_assistant import parse_cpu_output

        result = parse_cpu_output(sample_cpu_output_high, "cisco_xe")
        assert result == 75

    def test_parse_cpu_output_invalid_format(self):
        """Test handling of unparseable CPU output."""
        from network_assistant import parse_cpu_output

        result = parse_cpu_output("Invalid output format", "cisco_xe")
        assert result is None

    def test_parse_cpu_output_empty_string(self):
        """Test handling of empty output."""
        from network_assistant import parse_cpu_output

        result = parse_cpu_output("", "cisco_xe")
        assert result is None


class TestRoutingProtocolParsing:
    """Tests for routing protocol detection in config."""

    def test_parse_routing_protocols_ospf(self, sample_show_run_ospf):
        """Test detecting OSPF in config."""
        from network_assistant import parse_routing_protocols

        result = parse_routing_protocols(sample_show_run_ospf)
        assert "OSPF" in result

    def test_parse_routing_protocols_bgp(self, sample_show_run_bgp):
        """Test detecting BGP in config."""
        from network_assistant import parse_routing_protocols

        result = parse_routing_protocols(sample_show_run_bgp)
        assert "BGP" in result

    def test_parse_routing_protocols_multiple(self):
        """Test detecting multiple routing protocols."""
        from network_assistant import parse_routing_protocols

        config = """
router ospf 1
 network 10.0.0.0 0.255.255.255 area 0
!
router bgp 65001
 neighbor 192.168.1.1 remote-as 65002
!
"""
        result = parse_routing_protocols(config)
        assert "OSPF" in result
        assert "BGP" in result

    def test_parse_routing_protocols_none(self):
        """Test config with no routing protocols."""
        from network_assistant import parse_routing_protocols

        config = """
interface GigabitEthernet0/0
 ip address 10.0.0.1 255.255.255.0
!
"""
        result = parse_routing_protocols(config)
        assert result == []


class TestSecurityPolicyParsing:
    """Tests for security policy detection in config."""

    def test_parse_security_policies_ssh_only(self, sample_show_run_security):
        """Test detecting SSH-only transport."""
        from network_assistant import parse_security_policies

        result = parse_security_policies(sample_show_run_security)
        assert result["ssh_required"] is True
        assert result["telnet_disabled"] is True

    def test_parse_security_policies_telnet_enabled(self, sample_show_run_bgp):
        """Test detecting telnet enabled (transport input telnet ssh)."""
        from network_assistant import parse_security_policies

        result = parse_security_policies(sample_show_run_bgp)
        # telnet is in the transport input line
        assert result["telnet_disabled"] is False

    def test_parse_security_policies_no_vty(self):
        """Test config with no VTY lines."""
        from network_assistant import parse_security_policies

        config = """
interface GigabitEthernet0/0
 ip address 10.0.0.1 255.255.255.0
!
"""
        result = parse_security_policies(config)
        # Default to secure assumptions when no info available
        assert "ssh_required" in result
        assert "telnet_disabled" in result
