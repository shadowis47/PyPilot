"""Хранение данных PyPilot: кэш обновлений, пользовательские наборы, info.jh."""

import json
import os
from datetime import datetime, timedelta

from ..config import (
    APP_AUTHOR, APP_NAME, APP_VERSION,
    CACHE_FILE, CACHE_TTL_HOURS, CUSTOM_SETS_FILE, INFO_FILE,
)


def _validate_updates(data):
    if not isinstance(data, list):
        return None
    valid = []
    for item in data:
        if isinstance(item, (list, tuple)) and len(item) == 3:
            if all(isinstance(x, str) for x in item):
                valid.append(tuple(item))
    return valid


def load_cache():
    if not os.path.exists(CACHE_FILE):
        return None
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or "timestamp" not in data or "updates" not in data:
            raise ValueError("Invalid cache structure")
        cached_time = datetime.fromisoformat(data["timestamp"])
        if datetime.now() - cached_time >= timedelta(hours=CACHE_TTL_HOURS):
            return None
        updates = _validate_updates(data["updates"])
        if updates is None:
            raise ValueError("Invalid updates format")
        return updates
    except Exception:
        try:
            os.remove(CACHE_FILE)
        except Exception:
            pass
        return None


def save_cache(updates):
    try:
        data = {"timestamp": datetime.now().isoformat(), "updates": updates}
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def load_custom_sets():
    if not os.path.exists(CUSTOM_SETS_FILE):
        return {}
    try:
        with open(CUSTOM_SETS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_custom_sets(data):
    try:
        with open(CUSTOM_SETS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_info_content():
    if not os.path.exists(INFO_FILE):
        text = f"{APP_NAME} v{APP_VERSION}\nby {APP_AUTHOR}\n\nУправление библиотеками Python на максималках."
        with open(INFO_FILE, "w", encoding="utf-8") as f:
            f.write(text)
        return text
    try:
        with open(INFO_FILE, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return "Не удалось загрузить информацию."
