import os
import json

try:
    import platformdirs
    CONFIG_DIR = platformdirs.user_config_dir("yt_downloader")
except ImportError:
    # Fallback if platformdirs is not installed
    CONFIG_DIR = os.path.expanduser("~/.config/yt_downloader")

CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "output_dir": ".",
    "quality": "1080",
    "video_format": "mp4",
    "audio_format": "mp3",
    "auth_method": "none", # none, browser, cookies_txt
    "browser": "chrome",
    "cookies_path": "",
    "write_metadata": True,
    "write_thumbnail": True,
    "embed_thumbnail": False,
    "write_info_json": True,
    "subs_enabled": False,
    "subs_langs": "en.*",
    "subs_type": "auto",
    "gemini_api_key": "",
    "presets": {
        "Default": {
            "format_type": "video",
            "quality": "1080",
            "audio_format": "mp3",
            "write_thumbnail": True,
            "write_metadata": True,
            "embed_thumbnail": False,
            "subs_enabled": False
        },
        "Podcast Mode": {
            "format_type": "audio",
            "audio_format": "mp3",
            "write_thumbnail": True,
            "write_metadata": True,
            "embed_thumbnail": True,
            "subs_enabled": False
        },
        "Archive Mode": {
            "format_type": "video",
            "quality": "best",
            "write_metadata": True,
            "embed_thumbnail": True,
            "write_thumbnail": True,
            "subs_enabled": True
        }
    }
}

def load_config():
    """
    Loads configuration from disk, merging with defaults.
    """
    config = DEFAULT_CONFIG.copy()
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                saved_config = json.load(f)
                config.update(saved_config)
        except Exception as e:
            print(f"Warning: Could not load config file: {e}")
            
    return config

def save_config(config):
    """
    Saves configuration to disk.
    """
    try:
        if not os.path.exists(CONFIG_DIR):
            os.makedirs(CONFIG_DIR)
            
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=4)
        print(f"Configuration saved to {CONFIG_FILE}")
    except Exception as e:
        print(f"Warning: Could not save config file: {e}")
