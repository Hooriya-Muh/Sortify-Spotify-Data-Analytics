from database import connect_to_database
from spotify_api import add_to_playlist

def make_alltime_playlist(session_id, playlist_id, token):
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("""
                   SELECT song_id, e_score, plays_total FROM listening_history
                   WHERE session_id = %s ORDER BY e_score DESC
                   """, (session_id,)
                   )
    
    columns = [desc[0] for desc in cursor.description]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]

    top_plays = max(row['plays_total'] for row in results)
    min_plays = int(top_plays * 0.07) 
    
    track_uris = [
        f"spotify:track:{row['song_id']}"
        for row in results
        if row['e_score'] >= 0.4 and row['plays_total'] >= min_plays and isinstance(row.get("song_id"), str)
]   
    top_uris = track_uris[:len(track_uris) // 2] or track_uris

    add_to_playlist(token, playlist_id, top_uris)

    cursor.close()
    connection.close()

    return True

def make_filtered_playlist(playlist_id, songs, min_plays=None):

    if min_plays is None:
        top_plays = max(row['plays'] for row in songs)
        min_plays = int(top_plays * 0.07) 

    track_uris = [
        f"spotify:track:{row['song_id']}"
        for row in songs
        if row['e_score'] >= 0.4 and row['plays'] >= min_plays
    ]

    top_uris = track_uris[:len(track_uris) // 2] or track_uris
    add_to_playlist(playlist_id, top_uris)
