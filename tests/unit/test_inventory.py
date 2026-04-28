"""Unit tests for device inventory loading and management."""

import pytest
import os
import tempfile
import yaml


class TestEnvVarExpansion:
    """Tests for environment variable expansion in config values."""

    def test_expand_single_env_var(self, mock_env_vars):
        """Test expanding a single ${VAR} pattern."""
        # Import here to avoid import errors before implementation
        from network_assistant import expand_env_vars

        result = expand_env_vars("${DEVICE_USERNAME}")
        assert result == "cisco"

    def test_expand_multiple_env_vars(self, mock_env_vars):
        """Test expanding multiple ${VAR} patterns in one string."""
        from network_assistant import expand_env_vars

        result = expand_env_vars("user=${DEVICE_USERNAME},pass=${DEVICE_PASSWORD}")
        assert result == "user=cisco,pass=cisco"

    def test_expand_missing_env_var_returns_empty(self, clear_env_vars):
        """Test that missing env vars expand to empty string."""
        from network_assistant import expand_env_vars

        result = expand_env_vars("${NONEXISTENT_VAR}")
        assert result == ""

    def test_expand_no_env_var_unchanged(self):
        """Test that strings without ${} are returned unchanged."""
        from network_assistant import expand_env_vars

        result = expand_env_vars("plain_string")
        assert result == "plain_string"

    def test_expand_mixed_content(self, mock_env_vars):
        """Test expanding mixed content with text and env vars."""
        from network_assistant import expand_env_vars

        result = expand_env_vars("host:10.10.20.175,user:${DEVICE_USERNAME}")
        assert result == "host:10.10.20.175,user:cisco"


class TestInventoryLoading:
    """Tests for YAML inventory loading."""

    def test_load_inventory_from_yaml(self, sample_inventory_yaml, mock_env_vars):
        """Test loading inventory from YAML content."""
        from network_assistant import load_device_inventory

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(sample_inventory_yaml)
            f.flush()

            try:
                inventory = load_device_inventory(f.name)
                assert "environments" in inventory
                assert "devnet-sandbox" in inventory["environments"]
                assert "dist-rtr01" in inventory["environments"]["devnet-sandbox"]["devices"]
            finally:
                os.unlink(f.name)

    def test_load_inventory_expands_env_vars(self, sample_inventory_yaml, mock_env_vars):
        """Test that env vars are expanded when loading inventory."""
        from network_assistant import load_device_inventory

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(sample_inventory_yaml)
            f.flush()

            try:
                inventory = load_device_inventory(f.name)
                device = inventory["environments"]["devnet-sandbox"]["devices"]["dist-rtr01"]
                # Env vars should be expanded
                assert device["username"] == "cisco"
                assert device["password"] == "cisco"
            finally:
                os.unlink(f.name)

    def test_load_inventory_file_not_found(self):
        """Test that missing file raises appropriate error."""
        from network_assistant import load_device_inventory

        with pytest.raises(FileNotFoundError):
            load_device_inventory("/nonexistent/path/devices.yaml")


class TestDeviceLookup:
    """Tests for device lookup from inventory."""

    def test_get_device_from_inventory_found(self, sample_inventory_yaml, mock_env_vars):
        """Test getting a device that exists in inventory."""
        from network_assistant import load_device_inventory, get_device_from_inventory

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(sample_inventory_yaml)
            f.flush()

            try:
                inventory = load_device_inventory(f.name)
                device = get_device_from_inventory(inventory, "dist-rtr01")

                assert device is not None
                assert device["host"] == "10.10.20.175"
                assert device["device_type"] == "cisco_xe"
            finally:
                os.unlink(f.name)

    def test_get_device_from_inventory_not_found(self, sample_inventory_yaml, mock_env_vars):
        """Test getting a device that doesn't exist returns None."""
        from network_assistant import load_device_inventory, get_device_from_inventory

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(sample_inventory_yaml)
            f.flush()

            try:
                inventory = load_device_inventory(f.name)
                device = get_device_from_inventory(inventory, "nonexistent-device")

                assert device is None
            finally:
                os.unlink(f.name)

    def test_get_device_uses_active_environment(self, sample_inventory_yaml, mock_env_vars):
        """Test that device lookup uses the active environment."""
        from network_assistant import load_device_inventory, get_device_from_inventory

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(sample_inventory_yaml)
            f.flush()

            try:
                inventory = load_device_inventory(f.name)
                # dist-rtr01 is in devnet-sandbox (active), should be found
                device = get_device_from_inventory(inventory, "dist-rtr01")
                assert device is not None

                # prod-rtr01 is in production (not active), should not be found
                device = get_device_from_inventory(inventory, "prod-rtr01")
                assert device is None
            finally:
                os.unlink(f.name)
