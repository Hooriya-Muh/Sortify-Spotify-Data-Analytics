# src/spotify_api.py

import time
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from auth import get_token, get_valid_token
from utils import handle_spotify_error
import time

def get_spotify_client():
    """
    Get a Spotify client with the current token.
    Handles both dictionary and string token formats.
    """
    try:
        token_data = get_token()
        if isinstance(token_data, dict) and "access_token" in token_data:
            # Debug output to verify token
            token = token_data["access_token"]
            print(f"Using token: {token[:10]}...{token[-10:] if len(token) > 20 else ''}")
            return spotipy.Spotify(auth=token)
        elif isinstance(token_data, str) and token_data:
            # Handle case where token is just a string
            print(f"Using string token: {token_data[:10]}...")
            return spotipy.Spotify(auth=token_data)
        else:
            raise Exception(f"Invalid token format: {type(token_data)}")
    except Exception as e:
        print(f"Error getting Spotify client: {str(e)}")
        raise Exception(f"Spotify token error: {str(e)}")


def search_track(track_name, artist_name, token=None):
    """
    Search for a track by name and artist.
    Returns the track ID if found, None otherwise.
    """
    try:
        if token:
            sp = spotipy.Spotify(auth=token)
        else:
            sp = get_spotify_client()
            
        query = f"track:{track_name} artist:{artist_name}"
        print(f"Searching for: {query}")
        
        results = sp.search(q=query, limit=1, type="track")
        tracks = results.get("tracks", {}).get("items", [])
        
        if tracks:
            return tracks[0]["id"]
        return None
    except Exception as e:
        print(f"Error searching for track: {str(e)}")
        return None


def get_playlists():
    """
    Get the current user's playlists.
    Returns a list of playlist objects.
    """
    try:
        sp = get_spotify_client()
        playlists = []
        offset = 0

        while True:
            response_check = sp.current_user_playlists(limit=50, offset=offset)
            if not response_check["items"]:
                break

            for playlist in response_check["items"]:
                playlists.append({
                    "id":    playlist["id"],
                    "name":  playlist["name"],
                    "tracks": playlist["tracks"]["total"],
                    "public": playlist["public"],
                    "url":   playlist["external_urls"]["spotify"]
                })

            if not response_check["next"]:
                break
            offset += 50

        return playlists
    except Exception as e:
        print(f"Error getting playlists: {str(e)}")
        return []


def create_playlist(token, playlist_name="Sortify Playlist", description="Created with Sortify", public=True, public_var=None,):
    """
    Create a new playlist for the current user.
    
    Args:
        playlist_name: Name for the new playlist (default: "Sortify Playlist")
        description: Description for the playlist (default: "Created with Sortify")
        public: Whether the playlist should be public (default: True)
        public_var: Alternative name for public parameter (for backward compatibility)
        
    Returns:
        The playlist ID and URL if successful, or an error message.
    """
    try:
        token = get_valid_token(token)
        if not token or "access_token" not in token:
            raise Exception("Access token invalid or expired")
        sp = spotipy.Spotify(auth=token["access_token"])
        user_id = sp.current_user()["id"]
        
        # Use public_var if provided, otherwise use public
        is_public = public_var if public_var is not None else public
        
        new_playlist = sp.user_playlist_create(
            user=user_id,
            name=playlist_name,
            public=is_public,
            description=description
        )
        return new_playlist["id"]
    except spotipy.exceptions.SpotifyException as e:
        print(f"Spotify error creating playlist: {str(e)}")
        return {"error": handle_spotify_error(e)}
    except Exception as e:
        print(f"Error creating playlist: {str(e)}")
        return {"error": f"Unexpected error: {e}"}


def add_to_playlist(token, playlist_id, track_uris):
    """
    Add tracks to a playlist.
    Takes a playlist ID and a list of track URIs.
    Returns the result if successful, or an error message.
    """
    try:
        token = get_valid_token(token)
        if not token or "access_token" not in token:
            raise Exception("Access token invalid or expired")
        sp = spotipy.Spotify(auth=token["access_token"])

        result = None
        
        # Add tracks in batches of 100 (Spotify API limit)
        for i in range(0, len(track_uris), 100):
            batch = track_uris[i:i+100]
            print(f"Adding batch of {len(batch)} tracks to playlist {playlist_id}")
            result = sp.playlist_add_items(
                playlist_id=playlist_id,
                items=batch
            )
            # Small delay to avoid rate limiting
            time.sleep(0.5)
            
        return result
    except spotipy.exceptions.SpotifyException as e:
        print(f"Spotify error adding to playlist: {str(e)}")
        return {"error": handle_spotify_error(e)}
    except Exception as e:
        print(f"Error adding to playlist: {str(e)}")
        return {"error": f"Unexpected error: {e}"}


def get_track_info(track_name, artist_name, token=None):
    """
    Get detailed information about a track by name and artist.
    Returns a dictionary with track information if found, None otherwise.
    """
    try:
        track_id = search_track(track_name, artist_name, token)
        if not track_id:
            return None
            
        if token:
            sp = spotipy.Spotify(auth=token)
        else:
            sp = get_spotify_client()
            
        track = sp.track(track_id)
        
        # Extract key information
        return {
            "id": track["id"],
            "name": track["name"],
            "artist": track["artists"][0]["name"],
            "album": track["album"]["name"],
            "release_date": track["album"]["release_date"],
            "duration_ms": track["duration_ms"],
            "popularity": track["popularity"],
            "uri": track["uri"],
            "cover_url": track["album"]["images"][0]["url"] if track["album"]["images"] else None
        }
    except Exception as e:
        print(f"Error getting track info: {str(e)}")
        return None


def get_song_info_batch(track_ids, token):
    """
    Fetch information for multiple tracks by ID.
    Returns a dictionary mapping track ID to track information.
    """
    try:
        if not track_ids:
            return {}
            
        print(f"Getting info for {len(track_ids)} tracks")
        sp = spotipy.Spotify(auth=token)
        
        # Process in batches of 50 (Spotify API limit)
        result = {}
        for i in range(0, len(track_ids), 50):
            batch = track_ids[i:i+50]
            response = sp.tracks(batch)
            
            for track in response.get("tracks", []):
                if track:
                    result[track["id"]] = {
                        "length": track["duration_ms"],
                        "cover_url": track["album"]["images"][0]["url"] 
                                    if track["album"]["images"] else None,
                        "name": track["name"],
                        "artist": track["artists"][0]["name"],
                        "album": track["album"]["name"],
                        "uri": track["uri"]
                    }
            
            # Small delay to avoid rate limiting
            time.sleep(0.2)
            
        return result
    except Exception as e:
        print(f"[BatchError] {e}")
        return {tid: {"length": 0, "cover_url": None} for tid in track_ids}


def get_artist_images(artist_ids, token):
    """
    Fetch images for artists by ID.
    Returns a dictionary mapping artist ID to image URL.
    """
    try:
        if not artist_ids:
            return {}
            
        sp = spotipy.Spotify(auth=token)
        images = {}
        
        for artist_id in artist_ids:
            try:
                artist = sp.artist(artist_id)
                images[artist_id] = artist["images"][0]["url"] if artist["images"] else None
                # Small delay to avoid rate limiting
                time.sleep(0.1)
            except Exception as e:
                print(f"[ArtistError] {artist_id}: {e}")
                images[artist_id] = None
                
        return images
    except Exception as e:
        print(f"Error getting artist images: {str(e)}")
        return {aid: None for aid in artist_ids}


def get_artist_images_batch(artist_ids, token):
    """
    Fetch images for up to 50 artists per request.
    Returns a dict mapping artist_id -> image URL (or None).
    """
    try:
        if not artist_ids:
            return {}
            
        print(f"Getting images for {len(artist_ids)} artists")
        sp = spotipy.Spotify(auth=token)
        images = {}
        
        for i in range(0, len(artist_ids), 50):
            batch = artist_ids[i:i+50]
            try:
                resp = sp.artists(batch)
                for artist in resp.get("artists", []):
                    imgs = artist.get("images", [])
                    images[artist["id"]] = imgs[0]["url"] if imgs else None
            except Exception as e:
                print(f"[BatchArtistError] Batch of {len(batch)} artists: {e}")
                for aid in batch:
                    images.setdefault(aid, None)
            
            # Small delay to avoid rate limiting
            time.sleep(0.2)
            
        return images
    except Exception as e:
        print(f"Error in batch artist image fetch: {str(e)}")
        return {aid: None for aid in artist_ids}


def get_song_length(track_id, token):
    """
    Fetch just the duration (in ms) for a single track.
    Wraps get_song_info_batch under the hood.
    """
    try:
        info = get_song_info_batch([track_id], token)
        return info.get(track_id, {}).get("length", 0)
    except Exception as e:
        print(f"Error getting song length: {str(e)}")
        return 0


def get_current_user_profile(token=None):
    """
    Get the current user's profile information.
    Returns a dictionary with user information if successful.
    """
    try:
        if token:
            sp = spotipy.Spotify(auth=token)
        else:
            sp = get_spotify_client()
            
        user = sp.current_user()
        return {
            "id": user["id"],
            "name": user["display_name"],
            "email": user.get("email"),
            "image": user["images"][0]["url"] if user.get("images") else None,
            "product": user.get("product")  # 'premium', 'free', etc.
        }
    except Exception as e:
        print(f"Error getting user profile: {str(e)}")
        return None
