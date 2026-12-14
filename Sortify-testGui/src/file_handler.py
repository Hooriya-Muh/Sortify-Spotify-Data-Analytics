import os
import json
from utils import timestamp_format, valid_json
from spotify_api import get_song_info_batch
from database import insert_data, get_cached_tracks, insert_into_cache

def parse_json(folder_path, session_id, token=None):
    song_data = {}
    new_songs = set()
    data_entries = []

    for root, _, files in os.walk(folder_path):
        for filename in files:
            if not filename.endswith(".json"):
                continue
            if filename.startswith("Streaming_History_Video"):
                continue 
            file_path = os.path.join(root, filename)
            if not valid_json(file_path):
                continue

            with open(file_path, encoding="utf-8") as file:
                try:
                    data_list = json.load(file)
                except json.JSONDecodeError:
                    continue

                for data in data_list:
                    song_uri = data.get("spotify_track_uri")
                    if not song_uri or not data.get("master_metadata_track_name"):
                        continue
                    song_id = song_uri.split(":")[-1]
                    new_songs.add(song_id)
                    data_entries.append(data)

    song_lengths = {}
    new_songs = list(new_songs)

    if token:
        cached_tracks = get_cached_tracks()
        cached_ids = set(cached_tracks.keys())
        uncached_ids = list(set(new_songs) - cached_ids)


        for i in range(0, len(uncached_ids), 50):
            batch = uncached_ids[i:i+50]
            batch_lengths = get_song_info_batch(batch, token.get("access_token"))
            song_lengths.update(batch_lengths)

        for song_id in cached_ids:
            song_lengths[song_id] = {
                "length": cached_tracks[song_id]["length"],
                "cover_url": cached_tracks[song_id]["cover_url"]
            }


        cached_tracks = get_cached_tracks()
        print(f"[CACHE DEBUG] Sample entry: {list(cached_tracks.items())[:1]}")

        insert_into_cache(song_lengths)
        

    else:
        print("[⚠️ Warning] No token provided — skipping track length and caching.")

    for data in data_entries:
        timestamp = timestamp_format(data.get("ts"))
        if not timestamp:
            continue

        song_uri = data.get("spotify_track_uri")
        if not song_uri or not data.get("master_metadata_track_name") or data.get("spotify_episode_uri"):
            continue

        song_id = song_uri.split(":")[-1]
        artist_uri = data.get("master_metadata_album_artist_uri")
        artist_id = artist_uri.split(":")[-1] if artist_uri else None
        length = song_lengths.get(song_id, {}).get("length", 0)
        ms_played = data.get("ms_played") or 0

        length = song_lengths.get(song_id, {}).get("length")

        ms_played = data.get("ms_played") or 0

        if not length:
            ms_played_altered = ms_played
            length = ms_played
        else:
            ms_played_altered = min(ms_played, length)

        if song_id not in song_data:
            song_data[song_id] = {
                "track_id": song_id,
                "track_name": data.get("master_metadata_track_name"),
                "artist": data.get("master_metadata_album_artist_name"),
                "album": data.get("master_metadata_album_album_name"),
                "track_length": length,
                "artist_id": artist_id,
                "plays": [{"timestamp": timestamp, "ms_played": ms_played_altered}],
                "play_count": 1,
                "total_time": ms_played_altered,
                "streams": int(ms_played_altered >= 30000),
                "ms_streams": ms_played_altered if ms_played_altered >= 30000 else 0,
                "e_score": 0
            }
        else:
            entry = song_data[song_id]
            entry["plays"].append({"timestamp": timestamp, "ms_played": ms_played_altered})
            entry["play_count"] += 1
            entry["total_time"] += ms_played_altered
            if ms_played_altered >= 30000:
                entry["streams"] += 1
                entry["ms_streams"] += ms_played_altered

            if entry["streams"] > 0 and length > 0:
                entry["e_score"] = round(entry["ms_streams"] / (entry["streams"] * length), 3)

    insert_data(song_data, session_id)
    return song_data
