# Basic helper functions 

import json
from datetime import datetime

def timestamp_format(ts):
    """ Converts the JSON timestamp to datetime object """
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None

def valid_json(file_path):
    """ Validates the JSON file """
    try:
        with open (file_path, encoding="utf-8") as file:
            json.load(file)
        return True
    except (json.JSONDecodeError, FileNotFoundError):
        return False

def convert_ms(ms):
    """ Converts milliseconds to minutes """
    return round(ms / 60000, 2) if ms > 0 else 0

def handle_spotify_error(error):
    """Processes Spotify API errors and returns user-friendly messages."""
    error_msg = str(error).lower()

    error_map = {
        "expired": "Access token expired. Please log in again.",
        "rate limit": "Rate limit exceeded. Try again later.",
        "duplicate": "A playlist with this name already exists.",
        "not found": "Requested item not found.",
        "permission": "You don't have permission to perform this action."
    }

    for key, message in error_map.items():
        if key in error_msg:
            return f"Spotify API Error: {message}"

    return f"Spotify API Error: {error_msg}"
