from typing import Any
import os
import re
import yaml
from mcp.server.fastmcp import FastMCP

# Netmiko imports for SSH connectivity
try:
    from netmiko import ConnectHandler
    from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException
    NETMIKO_AVAILABLE = True
except ImportError:
    NETMIKO_AVAILABLE = False
    NetmikoTimeoutException = Exception
    NetmikoAuthenticationException = Exception

# --------------------------------------------------
# Initialize the FastMCP server with a unique name.
# This name identifies the assistant when used with an MCP client like Claude Desktop.
# --------------------------------------------------
mcp = FastMCP("network-assistant")

# --------------------------------------------------
# Configuration
# --------------------------------------------------
INVENTORY_FILE = os.environ.get("DEVICE_INVENTORY", "devices.yaml")

# --------------------------------------------------
# Environment Variable Expansion
# --------------------------------------------------
def expand_env_vars(value: str) -> str:
    """Expand ${VAR} patterns in string values with environment variable values.

    Args:
        value: String potentially containing ${VAR} patterns

    Returns:
        String with all ${VAR} patterns replaced with their env var values.
        Missing env vars are replaced with empty string.
    """
    pattern = r'\$\{([^}]+)\}'

    def replacer(match):
        var_name = match.group(1)
        return os.environ.get(var_name, "")

    return re.sub(pattern, replacer, value)


def _expand_dict_env_vars(d: dict) -> dict:
    """Recursively expand environment variables in all string values of a dict."""
    result = {}
    for key, value in d.items():
        if isinstance(value, str):
            result[key] = expand_env_vars(value)
        elif isinstance(value, dict):
            result[key] = _expand_dict_env_vars(value)
        elif isinstance(value, list):
            result[key] = [
                _expand_dict_env_vars(item) if isinstance(item, dict)
                else expand_env_vars(item) if isinstance(item, str)
                else item
                for item in value
            ]
        else:
            result[key] = value
    return result


# --------------------------------------------------
# Device Inventory Management
# --------------------------------------------------
def load_device_inventory(filepath: str = None) -> dict:
    """Load device inventory from YAML file with env var expansion.

    Args:
        filepath: Path to YAML inventory file. Defaults to INVENTORY_FILE.

    Returns:
        Dict containing environments and devices with credentials expanded.

    Raises:
        FileNotFoundError: If inventory file doesn't exist.
    """
    if filepath is None:
        filepath = INVENTORY_FILE

    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Inventory file not found: {filepath}")

    with open(filepath, 'r') as f:
        inventory = yaml.safe_load(f)

    # Expand environment variables in all string values
    return _expand_dict_env_vars(inventory)


def get_device_from_inventory(inventory: dict, device_name: str) -> dict | None:
    """Look up a device by name from the active environment.

    Args:
        inventory: Loaded inventory dict
        device_name: Name of device to look up

    Returns:
        Device dict with connection params, or None if not found.
    """
    active_env = inventory.get("active_environment", "")
    environments = inventory.get("environments", {})

    if active_env not in environments:
        return None

    devices = environments[active_env].get("devices", {})
    return devices.get(device_name)


# --------------------------------------------------
# CPU Output Parsing
# --------------------------------------------------
def parse_cpu_output(output: str, device_type: str) -> int | None:
    """Parse CPU utilization from show processes cpu output.

    Args:
        output: Raw CLI output from 'show processes cpu'
        device_type: Netmiko device type (cisco_xe, cisco_ios, etc.)

    Returns:
        CPU percentage as integer, or None if parsing fails.
    """
    if not output:
        return None

    # Pattern for IOS/IOS-XE/NX-OS: "CPU utilization for five seconds: XX%"
    patterns = [
        r'CPU utilization for five seconds:\s*(\d+)%',
        r'five seconds:\s*(\d+)%',
    ]

    for pattern in patterns:
        match = re.search(pattern, output, re.IGNORECASE)
        if match:
            return int(match.group(1))

    return None


# --------------------------------------------------
# Status Determination Logic
# --------------------------------------------------
def determine_status(cpu_percent: int | None, reachable: bool) -> str:
    """Determine device status based on CPU and reachability.

    Args:
        cpu_percent: CPU utilization percentage (0-100)
        reachable: Whether the device is reachable

    Returns:
        Status string: "up", "warning", or "down"
    """
    if not reachable:
        return "down"

    if cpu_percent is None:
        return "down"

    if cpu_percent >= 70:
        return "warning"

    return "up"


def handle_connection_error(error: Exception) -> dict:
    """Convert connection errors to standardized response dict.

    Args:
        error: Exception from connection attempt

    Returns:
        Dict with status="down" and error description.
    """
    if isinstance(error, NetmikoTimeoutException):
        error_msg = "Connection timeout"
    elif isinstance(error, NetmikoAuthenticationException):
        error_msg = "Authentication failed"
    else:
        error_msg = str(error)

    return {
        "cpu_usage": "N/A",
        "status": "down",
        "error": error_msg
    }


# --------------------------------------------------
# Device Connection Functions
# --------------------------------------------------
def connect_to_device(device_params: dict) -> "ConnectHandler":
    """Establish SSH connection to a network device.

    Args:
        device_params: Dict with host, device_type, username, password

    Returns:
        Netmiko ConnectHandler instance

    Raises:
        NetmikoTimeoutException: Connection timeout
        NetmikoAuthenticationException: Auth failure
    """
    connection_params = {
        "device_type": device_params["device_type"],
        "host": device_params["host"],
        "username": device_params["username"],
        "password": device_params["password"],
        "timeout": device_params.get("timeout", 10),
        "conn_timeout": 10,
    }
    return ConnectHandler(**connection_params)


def get_live_device_status(device_params: dict) -> dict:
    """Query a device and return its current status.

    Args:
        device_params: Device connection parameters

    Returns:
        Dict with cpu_usage and status fields.
    """
    try:
        with connect_to_device(device_params) as conn:
            output = conn.send_command("show processes cpu")
            cpu_percent = parse_cpu_output(output, device_params["device_type"])
            status = determine_status(cpu_percent, reachable=True)

            cpu_str = f"{cpu_percent}%" if cpu_percent is not None else "N/A"
            return {
                "cpu_usage": cpu_str,
                "status": status
            }
    except (NetmikoTimeoutException, NetmikoAuthenticationException) as e:
        return handle_connection_error(e)
    except Exception as e:
        return handle_connection_error(e)


# --------------------------------------------------
# Routing Protocol Parsing
# --------------------------------------------------
ROUTING_PATTERNS = {
    "OSPF": r'router ospf \d+',
    "BGP": r'router bgp \d+',
    "EIGRP": r'router eigrp \d+',
    "RIP": r'router rip',
    "ISIS": r'router isis',
}


def parse_routing_protocols(config: str) -> list[str]:
    """Detect routing protocols from running configuration.

    Args:
        config: Running configuration output

    Returns:
        List of detected routing protocol names.
    """
    protocols = []
    for protocol, pattern in ROUTING_PATTERNS.items():
        if re.search(pattern, config, re.IGNORECASE):
            protocols.append(protocol)
    return protocols


# --------------------------------------------------
# Security Policy Parsing
# --------------------------------------------------
def parse_security_policies(config: str) -> dict[str, bool]:
    """Detect security policies from running configuration.

    Args:
        config: Running configuration output

    Returns:
        Dict with ssh_required and telnet_disabled flags.
    """
    # Check for SSH version configuration
    ssh_enabled = bool(re.search(r'ip ssh version', config, re.IGNORECASE))

    # Check transport input lines for VTY
    transport_match = re.search(r'transport input\s+(.+)', config, re.IGNORECASE)

    if transport_match:
        transport_line = transport_match.group(1).lower()
        telnet_disabled = 'telnet' not in transport_line
        ssh_required = 'ssh' in transport_line
    else:
        # Default to secure assumptions when no transport config found
        telnet_disabled = True
        ssh_required = True

    return {
        "ssh_required": ssh_required,
        "telnet_disabled": telnet_disabled
    }


# --------------------------------------------------
# Live Network Standards Retrieval
# --------------------------------------------------
def get_live_network_standards(inventory: dict) -> dict:
    """Query devices and aggregate network standards.

    Args:
        inventory: Loaded device inventory

    Returns:
        Dict with routing_protocols, security_policies, etc.
    """
    active_env = inventory.get("active_environment", "")
    environments = inventory.get("environments", {})

    if active_env not in environments:
        return NETWORK_STANDARDS  # Fallback to static

    devices = environments[active_env].get("devices", {})

    all_protocols = set()
    ssh_required = True
    telnet_disabled = True

    # Sample first reachable device for config
    for device_name, device_params in devices.items():
        try:
            with connect_to_device(device_params) as conn:
                config = conn.send_command("show running-config")
                protocols = parse_routing_protocols(config)
                all_protocols.update(protocols)

                policies = parse_security_policies(config)
                if not policies["ssh_required"]:
                    ssh_required = False
                if not policies["telnet_disabled"]:
                    telnet_disabled = False

                # Got config from at least one device, that's enough
                break
        except Exception:
            continue

    return {
        "routing_protocols": list(all_protocols) if all_protocols else NETWORK_STANDARDS["routing_protocols"],
        "encapsulation": NETWORK_STANDARDS["encapsulation"],
        "security_policies": {
            "ssh_required": ssh_required,
            "telnet_disabled": telnet_disabled
        },
        "site_layout": NETWORK_STANDARDS["site_layout"],
        "approved_device_vendors": NETWORK_STANDARDS["approved_device_vendors"]
    }


# --------------------------------------------------
# Global inventory cache
# --------------------------------------------------
_inventory_cache = None


def _get_inventory():
    """Get cached inventory or load from file."""
    global _inventory_cache
    if _inventory_cache is None:
        try:
            _inventory_cache = load_device_inventory()
        except FileNotFoundError:
            _inventory_cache = {"environments": {}, "active_environment": ""}
    return _inventory_cache


# --------------------------------------------------
# Sample static network data.
# I am using this to focus on MCP concepts vs getting Data from a network API endpoint
# This could later be loaded from APIs (e.g., Cisco Catalyst Center, Meraki, RESTCONF, NETCONF).
# --------------------------------------------------
NETWORK_STANDARDS = {
    "routing_protocols": ["OSPF", "BGP"],
    "encapsulation": "VXLAN",
    "security_policies": {
        "ssh_required": True,
        "telnet_disabled": True
    },
    "site_layout": "hub-and-spoke",
    "approved_device_vendors": ["Cisco"]
}

DEVICE_STATUSES = {
    "core-sw1": {"cpu_usage": "32%", "status": "up"},
    "core-sw2": {"cpu_usage": "45%", "status": "up"},
    "edge-fw1": {"cpu_usage": "71%", "status": "warning"},
    "edge-fw2": {"cpu_usage": "28%", "status": "up"}
}

# --------------------------------------------------
# MCP Tool 1: Return current network standards.
# This tool is exposed to Claude via the MCP protocol.
# When the assistant needs standards context, it will call this.
# Now supports live data from devices when inventory is configured.
# --------------------------------------------------
@mcp.tool()
async def get_network_standards() -> dict[str, Any]:
    """Returns standard routing protocols, encapsulation, and security policies.

    If a device inventory is configured, queries live devices for actual
    routing protocols and security settings. Falls back to static data
    if no inventory or devices are unreachable.
    """
    inventory = _get_inventory()

    if inventory.get("environments"):
        return get_live_network_standards(inventory)

    return NETWORK_STANDARDS


# --------------------------------------------------
# MCP Tool 2: Return current status for a specific network device.
# The tool receives a device name and returns structured health info.
# Now supports live device queries when inventory is configured.
# --------------------------------------------------
@mcp.tool()
async def get_device_status(device_name: str) -> dict[str, str] | str:
    """Returns current status for a specific device.

    Args:
        device_name: Device identifier (e.g., 'dist-rtr01', 'core-sw1')

    Returns:
        dict: Device status with cpu_usage and status fields
        str: Error message if device not found

    If device is in inventory, queries live status via SSH.
    Falls back to static data for legacy device names.
    """
    # Try live inventory first
    inventory = _get_inventory()
    device_params = get_device_from_inventory(inventory, device_name)

    if device_params:
        return get_live_device_status(device_params)

    # Fallback to static data
    device = DEVICE_STATUSES.get(device_name)
    if device:
        return device

    return f"No status found for device: {device_name}"


# --------------------------------------------------
# MCP Tool 3: List all devices in the current inventory.
# --------------------------------------------------
@mcp.tool()
async def list_devices() -> dict[str, dict]:
    """Lists all devices in the active inventory environment.

    Returns:
        dict: Device names mapped to basic info (host, device_type)
    """
    inventory = _get_inventory()
    active_env = inventory.get("active_environment", "")
    environments = inventory.get("environments", {})

    if active_env not in environments:
        return {}

    devices = environments[active_env].get("devices", {})

    # Return sanitized device info (no credentials)
    return {
        name: {
            "host": params.get("host", ""),
            "device_type": params.get("device_type", "")
        }
        for name, params in devices.items()
    }


# --------------------------------------------------
# Start the MCP server using stdio transport.
# This is the method used by Claude Desktop to communicate with the assistant.
# --------------------------------------------------
if __name__ == "__main__":
    mcp.run(transport="stdio")
