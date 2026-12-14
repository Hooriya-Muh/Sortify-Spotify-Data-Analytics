
from collections import defaultdict
from typing import Dict, List, Any
from database import connect_to_database
from spotify_api import get_artist_images_batch


def generate_wrapped(
    session_id: str,
    year: int,
    token: str,
    top_n: int = 5
) -> Dict[str, Any]:
    """
    Produce a “wrapped” summary for a given session and year:
      - total listening time (minutes)
      - top N songs by stream count (>=30s)
      - top N artists by total ms played, including artwork URLs

    :param session_id: Spotify export session identifier
    :param year: calendar year to filter by
    :param token: valid Spotify OAuth token string
    :param top_n: how many top items to return
    :returns: {
        "session_id": str,
        "total_listening_time_minutes": float,
        "top_songs": List[str],
        "top_artists": List[{"id": str, "name": str, "image": Optional[str]}]
    }
    """
    conn = connect_to_database()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT
              ss.song_id,
              lh.name,
              lh.artist,
              lh.album,
              lh.song_length,
              ss.ms_played,
              lh.artist_id
            FROM song_sessions ss
            JOIN listening_history lh
              ON ss.song_id = lh.song_id
             AND ss.session_id = lh.session_id
            WHERE ss.session_id = %s
              AND YEAR(ss.time_stamp) = %s
        """, (session_id, year))
        rows = cursor.fetchall()
        cursor.close()

        # If no data, return an empty summary
        if not rows:
            return {
                "session_id": session_id,
                "total_listening_time_minutes": 0.0,
                "top_songs": [],
                "top_artists": []
            }

        # Accumulate per‐song stats
        song_map = defaultdict(lambda: {
            "name": "", "artist": "", "album": "",
            "ms_total": 0, "streams": 0
        })
        for row in rows:
            sid = row["song_id"]
            song_map[sid]["name"]    = row["name"]
            song_map[sid]["artist"]  = row["artist"]
            song_map[sid]["album"]   = row["album"]
            song_map[sid]["ms_total"] += row["ms_played"]
            if row["ms_played"] >= 30_000:
                song_map[sid]["streams"] += 1

        # Top songs by stream count
        songs_sorted = sorted(
            song_map.values(),
            key=lambda s: s["streams"],
            reverse=True
        )[:top_n]
        top_songs = [s["name"] for s in songs_sorted]

        # Accumulate per‐artist stats
        artist_map = defaultdict(lambda: {"name": "", "ms_total": 0})
        for row in rows:
            aid = row["artist_id"]
            if not aid:
                continue
            artist_map[aid]["name"]     = row["artist"]
            artist_map[aid]["ms_total"] += row["ms_played"]

        # Top artists by listening time
        top_artists_data = sorted(
            artist_map.items(),
            key=lambda item: item[1]["ms_total"],
            reverse=True
        )[:top_n]
        top_artist_ids = [aid for (aid, _) in top_artists_data]

        # Fetch artwork
        artist_images = get_artist_images_batch(top_artist_ids, token)

        top_artists = [
            {
                "id":   aid,
                "name": artist_map[aid]["name"],
                "image": artist_images.get(aid)
            }
            for aid in top_artist_ids
        ]

        # Compute total minutes listened
        total_ms = sum(s["ms_total"] for s in song_map.values())
        total_minutes = round(total_ms / (1000 * 60), 2)

        return {
            "session_id": session_id,
            "total_listening_time_minutes": total_minutes,
            "top_songs": top_songs,
            "top_artists": top_artists
        }

    finally:
        conn.close()
