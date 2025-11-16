"""
Configuration Manager for Run-Skill

Handles reading/writing configuration including MotherDuck token
Supports both environment variables and config file
"""

import json
import os
from pathlib import Path
from typing import Optional, Dict, Any


class ConfigManager:
    """Manage run-skill configuration"""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize config manager

        Args:
            config_path: Path to config file. If None, uses default location
        """
        if config_path:
            self.config_path = Path(config_path)
        else:
            # Default: data/config.json in project directory
            self.config_path = Path(__file__).parent.parent / "data" / "config.json"

        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Warning: Could not load config from {self.config_path}: {e}")
                return {}
        return {}

    def _save_config(self):
        """Save configuration to file"""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.config_path, 'w') as f:
            json.dump(self.config, f, indent=2)

    def get_motherduck_token(self) -> Optional[str]:
        """
        Get MotherDuck token from environment variable or config file

        Priority:
        1. MOTHERDUCK_TOKEN environment variable
        2. config.json file

        Returns:
            MotherDuck token or None
        """
        # First check environment variable
        env_token = os.getenv('MOTHERDUCK_TOKEN')
        if env_token:
            return env_token

        # Fall back to config file
        return self.config.get('motherduck_token')

    def set_motherduck_token(self, token: str):
        """
        Save MotherDuck token to config file

        Args:
            token: MotherDuck access token
        """
        self.config['motherduck_token'] = token
        self._save_config()

    def remove_motherduck_token(self):
        """Remove MotherDuck token from config file"""
        if 'motherduck_token' in self.config:
            del self.config['motherduck_token']
            self._save_config()

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get config value

        Args:
            key: Configuration key
            default: Default value if key doesn't exist

        Returns:
            Configuration value
        """
        return self.config.get(key, default)

    def set(self, key: str, value: Any):
        """
        Set config value

        Args:
            key: Configuration key
            value: Value to set
        """
        self.config[key] = value
        self._save_config()

    def has_motherduck_configured(self) -> bool:
        """Check if MotherDuck is configured"""
        return self.get_motherduck_token() is not None

    def get_all(self) -> Dict[str, Any]:
        """Get all configuration (excluding sensitive tokens in display)"""
        display_config = self.config.copy()

        # Mask token for display
        if 'motherduck_token' in display_config:
            token = display_config['motherduck_token']
            if len(token) > 20:
                display_config['motherduck_token'] = f"{token[:10]}...{token[-10:]}"

        return display_config


if __name__ == "__main__":
    # Test config manager
    config = ConfigManager()

    print("Config Manager Test")
    print("=" * 60)

    # Test getting token
    token = config.get_motherduck_token()
    if token:
        print(f"✓ MotherDuck configured: {token[:20]}...")
    else:
        print("✗ MotherDuck not configured")

    print(f"\nConfig file location: {config.config_path}")
    print(f"Config file exists: {config.config_path.exists()}")

    if config.config_path.exists():
        print(f"\nCurrent configuration:")
        for key, value in config.get_all().items():
            print(f"  {key}: {value}")
