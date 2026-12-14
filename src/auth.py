# src/auth.py

import os
import base64
import json
import requests
import spotipy
import time
from spotipy.oauth2 import SpotifyOAuth

token_info = None

def create_spotify_oauth():
    """
    Create and return a SpotifyOAuth object
    """
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI")
    
    if not client_id or not client_secret or not redirect_uri:
        raise Exception("Missing Spotify credentials in environment variables")
    
    scope = "user-library-read playlist-modify-public playlist-modify-private user-read-private"
    
    return SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=scope
    )

def exchange_code_for_token(code):
    """
    Exchange authorization code for access token directly using requests
    without using SpotifyOAuth.get_access_token
    """
    if not code:
        raise ValueError("Code parameter is required for token exchange")
        
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI")
    
    if not client_id or not client_secret or not redirect_uri:
        raise Exception("Missing Spotify credentials in environment variables")
    
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri
    }
    
    response = requests.post(
        "https://accounts.spotify.com/api/token",
        headers=headers,
        data=data
    )
    
    if response.status_code != 200:
        raise Exception(f"Failed to exchange code for token: {response.text}")
    
    # Store token info globally and return it
    global token_info
    token_info = response.json()
    return token_info

def refresh_access_token(refresh_token):
    """
    Refresh an access token with the provided refresh token
    """
    if not refresh_token:
        raise ValueError("Refresh token is required")
        
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    
    if not client_id or not client_secret:
        raise Exception("Missing Spotify credentials in environment variables")
    
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    
    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token
    }
    
    response = requests.post(
        "https://accounts.spotify.com/api/token",
        headers=headers,
        data=data
    )
    
    if response.status_code != 200:
        raise Exception(f"Failed to refresh token: {response.text}")
    
    refreshed_token = response.json()
    refreshed_token["refresh_token"] = refresh_token
    
    # Update global token info
    global token_info
    token_info = refreshed_token
    
    return refreshed_token

def get_token():
    """
    Get the current valid token.
    This should return the token without trying to exchange a code.
    """
    try:
        # Return the globally stored token if available
        global token_info
        
        if token_info and isinstance(token_info, dict) and "access_token" in token_info:
            # Check if token is expired and needs refresh
            import time
            if "expires_at" in token_info and time.time() > token_info["expires_at"] - 60:
                # Token is expired or close to expiring, refresh it
                if "refresh_token" in token_info:
                    print("Token expired, refreshing...")
                    return refresh_access_token(token_info["refresh_token"])
                else:
                    print("Token expired but no refresh token available")
                    return None
            
            # Token is still valid
            return token_info
        
        # No token available
        return None
    except Exception as e:
        print(f"Error retrieving token: {e}")
        return None

def save_token(token_data):
    """
    Save token information globally and optionally to persistent storage
    """
    global token_info
    token_info = token_data
    
    return token_data

def get_valid_token(token_info):
    """
    Ensure the access_token is still valid; if expired, refresh it.
    Returns a new token_info dict (with updated 'access_token' & 'expires_at'),
    or None on failure (which will force the user to log in again).
    """
    if not token_info or not isinstance(token_info, dict):
        return None

    expires_at = token_info.get("expires_at", 0)
    if expires_at and time.time() < expires_at - 60:
        return token_info

    refresh = token_info.get("refresh_token")
    if not refresh:
        return None

    try:
        new = refresh_access_token(refresh)
        new["expires_at"] = int(time.time()) + new["expires_in"]
        return new
    except Exception as e:
        print(f"❌ Failed to refresh Spotify token: {e}")
        return None