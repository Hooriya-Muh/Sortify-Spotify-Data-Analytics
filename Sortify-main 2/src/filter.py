# Applies user's filters for playlist generation or song visualization
from database import connect_to_database

def get_total_summary(session_id):
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("""
                   SELECT song_id, name, artist, album, plays_total, streams, ms_total, e_score 
                   FROM listening_history WHERE session_id = %s
                   ORDER BY ms_total DESC  
                   """, (session_id,)
                  )
    
    columns = [desc[0] for desc in cursor.description]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]

    cursor.close()
    connection.close()

    return results

def get_filtered_songs(session_id, start=None, end=None, artist=None, streams=None, sort_by=None, ascending=False):
    parameters = {
        "start": start,
        "end": end,
        "artist": artist,
    }

    valid_sort_fields = {"plays", "total_ms", "e_score", "streams", "lh.name", "lh.artist"}
    sort_field = sort_by if sort_by in valid_sort_fields else "total_ms"
    sort_order = "ASC" if ascending else "DESC"

    query = """
    SELECT ss.song_id, lh.name, lh.artist, lh.album, COUNT(*) AS plays,
           SUM(CASE WHEN ss.ms_played >= 30000 THEN 1 ELSE 0 END) AS streams,
           SUM(ss.ms_played) AS total_ms,
           (SUM(ss.ms_played) / NULLIF(lh.song_length, 0)) AS e_score
    FROM song_sessions ss
    JOIN listening_history lh ON ss.song_id = lh.song_id AND ss.session_id = lh.session_id
    WHERE ss.session_id = %s
    """

    params = [session_id]
    filter_dict = {
        "start": "ss.time_stamp >= %s",
        "end": "ss.time_stamp <= %s",
        "artist": "lh.artist = %s",
    }

    for key, condition in filter_dict.items():
        if parameters[key] is not None:
            query += " AND " + condition
            params.append(parameters[key])

    query += " GROUP BY ss.song_id, lh.name, lh.artist, lh.album"
    query += f" ORDER BY {sort_field} {sort_order}"

    connection = connect_to_database()
    cursor = connection.cursor()
    
    cursor.execute(query, tuple(params))
    columns = [desc[0] for desc in cursor.description]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    cursor.close()
    connection.close()

    if streams:
        results = [row for row in results if row["streams"] > 0]
    
    return results


def get_artists(session_id):
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT DISTINCT artist FROM listening_history WHERE session_id = %s ORDER BY artist ASC", (session_id,))
    
    results = list([row[0] for row in cursor.fetchall()])

    cursor.close()
    connection.close()

    return results

def get_date_range(session_id):
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT MIN(time_stamp), MAX(time_stamp) FROM song_sessions WHERE session_id = %s", (session_id,))
    
    results = cursor.fetchone()

    cursor.close()
    connection.close()

    start_date = results[0].strftime("%Y-%m-%d")
    end_date = results[1].strftime("%Y-%m-%d")
    
    return (start_date, end_date)

# ------------------------------------------------------------------------
# Supporting functions for playlist maker
# ------------------------------------------------------------------------

def ms_minimum(records_or_session_id, min_ms=30000):
    """
    Filter records by minimum milliseconds played.
    
    Args:
        records_or_session_id: Session ID string, list of records, or pandas DataFrame
        min_ms: Minimum milliseconds threshold (default: 30000 - 30 seconds)
        
    Returns:
        List of filtered records with msPlayed >= min_ms
    """
    if isinstance(records_or_session_id, str):
        connection = connect_to_database()
        cursor = connection.cursor()
        
        cursor.execute("""
            SELECT 
                song_id, 
                name AS "trackName", 
                artist AS "artistName", 
                album,
                ms_total AS "msPlayed",
                e_score,
                plays_total AS plays
            FROM listening_history
            WHERE session_id = %s
            AND ms_total >= %s
        """, (records_or_session_id, min_ms))
        
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        cursor.close()
        connection.close()
        
        return results
    
    elif hasattr(records_or_session_id, 'to_dict'):
        try:
            records_list = records_or_session_id.to_dict('records')
            return [record for record in records_list if record.get('msPlayed', 0) >= min_ms]
        except Exception as e:
            print(f"Error processing DataFrame in ms_minimum: {e}")
            return []
    
    elif isinstance(records_or_session_id, list):
        return [record for record in records_or_session_id if record.get('msPlayed', 0) >= min_ms]
    
    else:
        print(f"Error: ms_minimum received invalid type: {type(records_or_session_id)}")
        return []

def artist_match(records_or_session_id, artist_pattern):
    """
    Filter records by artist name matching a pattern.
    
    Args:
        records_or_session_id: Session ID string, list of records, or pandas DataFrame
        artist_pattern: String pattern to match in artist names (case insensitive)
        
    Returns:
        List of filtered records where artist name contains the pattern
    """
    if not artist_pattern:
        if isinstance(records_or_session_id, str):
            connection = connect_to_database()
            cursor = connection.cursor()
            
            cursor.execute("""
                SELECT 
                    song_id, 
                    name AS "trackName", 
                    artist AS "artistName", 
                    album,
                    ms_total AS "msPlayed",
                    e_score,
                    plays_total AS plays
                FROM listening_history
                WHERE session_id = %s
            """, (records_or_session_id,))
            
            columns = [desc[0] for desc in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            cursor.close()
            connection.close()
            
            return results
        elif hasattr(records_or_session_id, 'to_dict'):
            try:
                return records_or_session_id.to_dict('records')
            except Exception as e:
                print(f"Error converting DataFrame to dict in artist_match: {e}")
                return []
        else:
            return records_or_session_id
    
    if isinstance(records_or_session_id, str):
        connection = connect_to_database()
        cursor = connection.cursor()
        
        cursor.execute("""
            SELECT 
                song_id, 
                name AS "trackName", 
                artist AS "artistName", 
                album,
                ms_total AS "msPlayed",
                e_score,
                plays_total AS plays
            FROM listening_history
            WHERE session_id = %s 
            AND LOWER(artist) LIKE %s
        """, (records_or_session_id, f"%{artist_pattern.lower()}%"))
        
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        cursor.close()
        connection.close()
        
        return results
    
    elif hasattr(records_or_session_id, 'to_dict'):
        try:
            pattern = artist_pattern.lower()
            records_list = records_or_session_id.to_dict('records')
            return [
                record for record in records_list 
                if pattern in record.get('artistName', '').lower()
            ]
        except Exception as e:
            print(f"Error processing DataFrame in artist_match: {e}")
            return []
    
    elif isinstance(records_or_session_id, list):
        pattern = artist_pattern.lower()
        return [
            record for record in records_or_session_id 
            if pattern in record.get('artistName', '').lower()
        ]
    
    else:
        print(f"Error: artist_match received invalid type: {type(records_or_session_id)}")
        return []

def track_match(records_or_session_id, track_pattern):
    """
    Filter records by track name matching a pattern.
    
    Args:
        records_or_session_id: Session ID string, list of records, or pandas DataFrame
        track_pattern: String pattern to match in track names (case insensitive)
        
    Returns:
        List of filtered records where track name contains the pattern
    """
    if not track_pattern:
        if isinstance(records_or_session_id, str):
            connection = connect_to_database()
            cursor = connection.cursor()
            
            cursor.execute("""
                SELECT 
                    song_id, 
                    name AS "trackName", 
                    artist AS "artistName", 
                    album,
                    ms_total AS "msPlayed",
                    e_score,
                    plays_total AS plays
                FROM listening_history
                WHERE session_id = %s
            """, (records_or_session_id,))
            
            columns = [desc[0] for desc in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            cursor.close()
            connection.close()
            
            return results
        elif hasattr(records_or_session_id, 'to_dict'):
            try:
                return records_or_session_id.to_dict('records')
            except Exception as e:
                print(f"Error converting DataFrame to dict in track_match: {e}")
                return []
        else:
            return records_or_session_id
    
    if isinstance(records_or_session_id, str):
        connection = connect_to_database()
        cursor = connection.cursor()
        
        cursor.execute("""
            SELECT 
                song_id, 
                name AS "trackName", 
                artist AS "artistName", 
                album,
                ms_total AS "msPlayed",
                e_score,
                plays_total AS plays
            FROM listening_history
            WHERE session_id = %s 
            AND LOWER(name) LIKE %s
        """, (records_or_session_id, f"%{track_pattern.lower()}%"))
        
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        cursor.close()
        connection.close()
        
        return results
    
    elif hasattr(records_or_session_id, 'to_dict'):
        try:
            pattern = track_pattern.lower()
            records_list = records_or_session_id.to_dict('records')
            return [
                record for record in records_list 
                if pattern in record.get('trackName', '').lower()
            ]
        except Exception as e:
            print(f"Error processing DataFrame in track_match: {e}")
            return []
    
    elif isinstance(records_or_session_id, list):
        pattern = track_pattern.lower()
        return [
            record for record in records_or_session_id 
            if pattern in record.get('trackName', '').lower()
        ]
    
    else:
        print(f"Error: track_match received invalid type: {type(records_or_session_id)}")
        return []

def deduplicate_tracks(records_or_session_id):
    """
    Remove duplicate tracks, keeping only one instance of each track+artist combination.
    
    Args:
        records_or_session_id: Session ID string, list of records, or pandas DataFrame
        
    Returns:
        List with only one record per unique track+artist combination
    """
    if isinstance(records_or_session_id, str):
        connection = connect_to_database()
        cursor = connection.cursor()
        
        cursor.execute("""
            SELECT DISTINCT
                lh.song_id,
                lh.name AS "trackName", 
                lh.artist AS "artistName", 
                lh.album,
                lh.ms_total AS "msPlayed",
                lh.e_score,
                lh.plays_total AS plays
            FROM listening_history lh
            WHERE lh.session_id = %s
        """, (records_or_session_id,))
        
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        cursor.close()
        connection.close()
        
        return results
    
    elif hasattr(records_or_session_id, 'drop_duplicates'):
        try:
            subset = ['trackName', 'artistName'] if 'trackName' in records_or_session_id.columns else ['name', 'artist']
            deduped_df = records_or_session_id.drop_duplicates(subset=subset)
            return deduped_df.to_dict('records')
        except Exception as e:
            print(f"Error deduplicating DataFrame: {e}")
            try:
                records_list = records_or_session_id.to_dict('records')
            except:
                records_list = []
            return _deduplicate_list(records_list)
    
    elif isinstance(records_or_session_id, list):
        return _deduplicate_list(records_or_session_id)
    
    else:
        print(f"Error: deduplicate_tracks received invalid type: {type(records_or_session_id)}")
        return []

def _deduplicate_list(records_list):
    """Helper function to deduplicate a list of records."""
    seen = set()
    unique = []
    
    for record in records_list:
        if not isinstance(record, dict):
            continue
        
        track = record.get('trackName', record.get('name', 'Unknown Track'))
        artist = record.get('artistName', record.get('artist', 'Unknown Artist'))
        key = f"{track}|{artist}"
        
        if key not in seen:
            seen.add(key)
            unique.append(record)
    
    return unique

def apply_filters(records, start_date=None, end_date=None, min_ms=0, artist_query=None):
    """
    Apply multiple filters to a list of song records.

    Args:
        records (list): List of song records (dicts)
        start_date (str): Optional start date in 'YYYY-MM-DD' format
        end_date (str): Optional end date in 'YYYY-MM-DD' format
        min_ms (int): Minimum milliseconds played (default: 0)
        artist_query (str): Optional string to match artist name (case-insensitive)

    Returns:
        list: Filtered list of song records
    """
    filtered = records

    # Min ms_played filter
    if min_ms > 0:
        filtered = [r for r in filtered if r.get("ms_total", 0) >= min_ms]

    # Artist filter
    if artist_query:
        artist_query = artist_query.lower()
        filtered = [r for r in filtered if artist_query in r.get("artist", "").lower()]

    # Optional: timestamp filtering, if timestamps were included in session data
    # This is skipped unless you add timestamp to fetched MySQL data

    return filtered