# src/cards

from dash import html, dcc, Input, Output, State, callback_context, no_update
import dash_bootstrap_components as dbc
from datetime import datetime
import pandas as pd
import spotipy
import json

import filter     # your filter.py
import wrapped    # your wrapped.py
from database import fetch_all_song_data

from spotify_api import create_playlist, add_to_playlist
from database import get_cached_tracks
from filter import get_filtered_songs, deduplicate_tracks

# Define constants for theme colors
GOOGLE_DARK_BG = "#202124"
GOOGLE_DARK_TEXT = "#e8eaed"

def create_track_card(track, artist, album, cover_url, stats, dark_mode=False):
    """
    Create an enhanced track card with album cover, track details, and play statistics.
    
    Parameters:
    - track: Track name
    - artist: Artist name
    - album: Album name
    - cover_url: URL to album cover image
    - stats: Dictionary containing play statistics (plays, streams, ms_total)
    - dark_mode: Boolean to toggle dark mode styling
    
    Returns:
    - Dash Bootstrap Card component
    """
    # Calculate minutes played and format for display
    minutes_played = round(stats["ms_total"] / 60000, 1)
    
    # Default cover image if none provided
    if not cover_url:
        cover_url = "https://community.spotify.com/t5/image/serverpage/image-id/55829iC2AD64ADB887E2A5/image-size/large?v=v2&px=999"
    
    # Card background and text colors based on theme
    bg_color = "#2c2c2c" if dark_mode else "#fff"
    text_color = "#e8eaed" if dark_mode else "#212529"
    
    return dbc.Card([
        dbc.Row([
            # Album cover (left side)
            dbc.Col([
                html.Img(
                    src=cover_url,
                    style={
                        "width": "100%",
                        "aspectRatio": "1",
                        "objectFit": "cover",
                        "borderRadius": "10px",
                        "boxShadow": "0 2px 4px rgba(0,0,0,0.1)"
                    }
                )
            ], width=2, className="pl-3 d-flex align-items-center"),
            
            # Track details (right side)
            dbc.Col([
                html.H5(track, className="card-title mb-1", style={"fontWeight": "600", "color": text_color}),
                html.H6(artist, className="card-subtitle mb-2", style={"color": "#1DB954", "fontWeight": "500"}),
                
                # Album name (if available)
                html.Div(
                    album if album else "Single",
                    className="text-muted small mb-2",
                    style={"fontStyle": "italic"} if not album else {}
                ),
                
                # Play statistics in a row
                dbc.Row([
                    dbc.Col(
                        html.Div([
                            html.I(className="fas fa-play-circle mr-1", style={"color": "#1DB954"}),
                            f" {stats['plays']} plays"
                        ], className="font-weight-bold"),
                        width=4
                    ),
                    dbc.Col(
                        html.Div([
                            html.I(className="fas fa-headphones mr-1", style={"color": "#1DB954"}),
                            f" {stats['streams']} streams"
                        ]),
                        width=4
                    ),
                    dbc.Col(
                        html.Div([
                            html.I(className="fas fa-clock mr-1", style={"color": "#1DB954"}),
                            f" {minutes_played} mins"
                        ]),
                        width=4
                    )
                ], className="mt-2")
            ], width=9)
        ], className="no-gutters")
    ], className="mb-3 card-hover shadow-sm", 
    style={
        "backgroundColor": bg_color, 
        "borderRadius": "12px",
        "borderLeft": "4px solid #1DB954",
        "transition": "all 0.3s ease",
        "padding": "12px 5px"
    })

def process_records(rows, token_info=None, cover_cache=None):
    """
    Process listening records to extract statistics and track information.
    Fetch album covers from Spotify API when token is available.
    
    Parameters:
    - records: List of listening records
    - token_info: Spotify token information
    
    Returns:
    - stats: Dictionary with play statistics
    - tracks_info: Dictionary with track details
    """
    # Process records to create statistics and extract track info
    print(f"[DEBUG] Processing {len(rows)} rows into stats/tracks_info")
    stats = {}
    tracks_info = {}

    for row in rows:
        track = row["name"]
        artist = row["artist"]
        song_id = row["song_id"]
        key = (track, artist)

        stats[key] = {
            "plays": row["plays_total"],
            "streams": row["streams"],
            "ms_total": row["ms_total"]
        }

        cover_url = None
        if cover_cache and song_id in cover_cache:
            cover_url = cover_cache[song_id].get("cover_url")

        tracks_info[key] = {
            "track": track,
            "artist": artist,
            "album": row.get("album", ""),
            "cover_url": cover_url,  # ← don’t set "" by default
            "uri": None
        }


    return stats, tracks_info

def cards_dashboard(session_id, token_info, dark_mode=False):
    """
    Enhanced dashboard with stylish cards layout showing user listening statistics.
    """

    rows = fetch_all_song_data(session_id)
    cover_cache = get_cached_tracks() 
    stats, tracks_info = process_records(rows, token_info, cover_cache)    

    items = sorted(stats.items(), key=lambda x: x[1]["ms_total"], reverse=True)
    
    top_tracks = []
    for i, ((track, artist), st) in enumerate(items[:20]):
        key = (track, artist)
        info = tracks_info.get(key, {
            "track": track,
            "artist": artist,
            "album": "",
            "cover_url": ""
        })
        
        top_tracks.append(
            create_track_card(
                track=info["track"],
                artist=info["artist"],
                album=info["album"],
                cover_url=info["cover_url"],
                stats=st,
                dark_mode=dark_mode
            )
        )
    
    bg_color = GOOGLE_DARK_BG if dark_mode else "#f8f9fa"
    text_color = GOOGLE_DARK_TEXT if dark_mode else "#212529"
    
    print(f"[DEBUG] Rendering dashboard with {len(stats)} tracks")
    # Dashboard layout
    return html.Div([
        # Navbar
        dbc.Navbar(
            dbc.Container([
                dbc.Row([
                    dbc.Col(html.A("Sortify", href="/", 
                                  style={"fontWeight":"bold","fontSize":"24px",
                                         "color":"white" if dark_mode else "#000"}),
                           width={"size": 3}),
                    dbc.Col([
                        dbc.Nav([
                            dbc.NavItem(dbc.NavLink("Home", href="/")),
                            dbc.NavItem(dbc.NavLink("About", href="/about")),
                            dbc.NavItem(dbc.NavLink("Log Out", href="/"))
                        ], navbar=True)
                    ], width={"size": 6}, className="d-flex justify-content-center"),
                    dbc.Col(width={"size": 3})
                ], className="w-100")
            ]),
            color="dark" if dark_mode else "light",
            dark=dark_mode,
            className="mb-4"
        ),
        
        # Main content
        dbc.Container([
            # Stats summary cards
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4("Tracks", className="card-title text-center"),
                            html.H2(f"{len(stats)}", className="text-center")
                        ])
                    ], className="shadow-sm")
                ], width=12, md=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4("Total Plays", className="card-title text-center"),
                            html.H2(f"{sum(s['plays'] for _, s in stats.items())}", className="text-center")
                        ])
                    ], className="shadow-sm")
                ], width=12, md=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4("Hours Listened", className="card-title text-center"),
                            html.H2(f"{round(sum(s['ms_total'] for _, s in stats.items()) / 3600000, 1)}", className="text-center")
                        ])
                    ], className="shadow-sm")
                ], width=12, md=4),
            ], className="mb-4"),
            
            # Track search and filter section
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4("Track Explorer", className="mb-3"),
                            dbc.Row([
                                dbc.Col([
                                    dbc.Input(id="track-search", placeholder="Search tracks or artists...", type="text")
                                ], width=8),
                                dbc.Col([
                                    dbc.Select(
                                        id="sort-by",
                                        options=[
                                            {"label": "Most Time", "value": "time"},
                                            {"label": "Most Plays", "value": "plays"},
                                            {"label": "Most Streams", "value": "streams"}
                                        ],
                                        value="time"
                                    )
                                ], width=4)
                            ], className="mb-3")
                        ])
                    ], className="shadow-sm mb-4")
                ], width=12)
            ]),
            
            # Track cards
            dbc.Row([
                dbc.Col([
                    html.Div(id="track-cards-container", children=top_tracks),
                    dbc.Button("Show More", id="show-more-btn", color="success", className="mt-3 mb-5 w-100")
                ], width=12)
            ]),
            
            # Playlist maker
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader(html.H4("Create Playlist", className="mb-0")),
                        dbc.CardBody([
                            html.Div([
                                dbc.Label("Playlist Name"),
                                dbc.Input(id="pm-name", placeholder="My Spotify Playlist", type="text")
                            ], className="mb-3"),
                            
                            html.Div([
                                dbc.Label("Date Range"),
                                dbc.Checklist(
                                    id="pm-all",
                                    options=[{"label": "All Time", "value": "all"}],
                                    value=["all"],
                                    inline=True,
                                    className="mb-2"
                                ),
                                dbc.Row([
                                    dbc.Col(dcc.DatePickerSingle(
                                        id="pm-date-start",
                                        placeholder="Start Date",
                                        disabled=True
                                    ), width=6),
                                    dbc.Col(dcc.DatePickerSingle(
                                        id="pm-date-end",
                                        placeholder="End Date",
                                        disabled=True
                                    ), width=6)
                                ])
                            ], className="mb-3"),
                            
                            html.Div([
                                dbc.Label("Options"),
                                dbc.Checklist(
                                    id="pm-ignore",
                                    options=[{"label": "Only include tracks streamed (30+ seconds)", "value": "ign"}],
                                    value=["ign"],
                                    inline=True
                                )
                            ], className="mb-3"),
                            
                            html.Div([
                                dbc.Label("Filter by Artist (optional)"),
                                dbc.Input(id="pm-artists", placeholder="Artist name", type="text")
                            ], className="mb-3"),
                            
                            html.Div([
                                dbc.Label("Visibility"),
                                dbc.RadioItems(
                                    id="pm-public",
                                    options=[
                                        {"label": "Public", "value": True},
                                        {"label": "Private", "value": False}
                                    ],
                                    value=False,
                                    inline=True
                                )
                            ], className="mb-3"),
                            
                            dbc.Button("Create Playlist", id="pm-create", color="success", className="w-100", n_clicks=0)
                        ])
                    ], className="shadow-sm")
                ], width=12)
            ])
        ])
    ], style={"backgroundColor": bg_color, "color": text_color, "minHeight": "100vh"})
