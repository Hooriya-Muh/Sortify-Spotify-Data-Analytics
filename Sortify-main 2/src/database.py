# Stores data into MySQL
import mysql.connector
import os

DB_HOST = os.getenv("DATABASE_HOST")
DB_USER = os.getenv("DATABASE_USER")
DB_PASSWORD = os.getenv("DATABASE_PASSWORD")
DB_NAME = os.getenv("DATABASE_NAME")


def connect_to_database():
    connection = mysql.connector.connect( 
        host=DB_HOST, 
        user=DB_USER, 
        password=DB_PASSWORD, 
        database=DB_NAME
    )
    return connection
    
def insert_data(parsed_data, session_id):
    connection = connect_to_database()
    cursor = connection.cursor()

    total_query =  """
    INSERT INTO listening_history (song_id, name, artist, album, song_length,
    plays_total, ms_total, e_score, streams, ms_streams, artist_id, session_id)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    session_query = """
    INSERT INTO song_sessions (
    song_id, time_stamp, ms_played, session_id)
    VALUES (%s, %s, %s, %s)
    """
    total_history = []
    session_history = []
    
    for song_id, song_data in parsed_data.items():
        total_history.append((
            song_id,
            song_data["track_name"],
            song_data["artist"],
            song_data["album"],
            song_data["track_length"],
            song_data["play_count"],
            song_data["total_time"],
            song_data["e_score"],
            song_data["streams"],
            song_data["ms_streams"],
            song_data["artist_id"],
            session_id
        ))

        for play in song_data["plays"]:
            session_history.append((
                song_id,
                play["timestamp"],
                play["ms_played"],
                session_id
            ))

    cursor.executemany(total_query, total_history)
    cursor.executemany(session_query, session_history)
    connection.commit()
    cursor.close()
    connection.close()

def delete_session_data(session_id):
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("DELETE FROM listening_history WHERE session_id = %s", (session_id,))
    cursor.execute("DELETE FROM song_sessions WHERE session_id = %s", (session_id,))
    
    connection.commit()
    cursor.close()
    connection.close()

def update_values(session_id, song_id, length):
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("UPDATE listening_history SET song_length = %s WHERE session_id = %s AND song_id = %s", (length, session_id, song_id))
    cursor.execute("UPDATE listening_history SET e_score = ROUND(ms_streams / (song_length * streams), 3) WHERE session_id = %s AND song_id = %s AND streams > 0 AND song_length > 0", (session_id, song_id))

    connection.commit()
    cursor.close()
    connection.close()

def get_cached_tracks():
    connection = connect_to_database()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT song_id, duration_ms AS length, cover_url FROM track_cache")
    result = cursor.fetchall()

    cursor.close()
    connection.close()

    if not result:
        return {}
    
    return {row["song_id"]: {"length": row["length"], "cover_url": row["cover_url"]} for row in result}


def insert_into_cache(song_lengths):
    connection = connect_to_database()
    cursor = connection.cursor()

    data = []
    for song_id, info in song_lengths.items():
        length = info.get("length")
        cover_url = info.get("cover_url")

        if length and cover_url:
            data.append((song_id, length, cover_url))

    cursor.executemany("""
        INSERT IGNORE INTO track_cache (song_id, duration_ms, cover_url)
        VALUES (%s, %s, %s)
    """, data)

    connection.commit()
    connection.close()

def fetch_all_song_data(session_id):
    connection = connect_to_database()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT song_id, name, artist, album, song_length, plays_total, ms_total, e_score, streams, ms_streams, artist_id
        FROM listening_history
        WHERE session_id = %s
        ORDER BY ms_total DESC
    """, (session_id,))

    result = cursor.fetchall()

    cursor.close()
    connection.close()

    print(f"[DB] fetch_all_song_data: Retrieved {len(result)} rows for session {session_id}")
    return result


