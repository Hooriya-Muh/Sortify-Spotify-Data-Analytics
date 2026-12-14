# src/sortify_gui_prototype.py

import os
import io
import zipfile
import tempfile
import base64
import json
import traceback
import sys
import time
from urllib.parse import parse_qs

# Add the current directory to Python path to find modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from dash import Dash, html, dcc, Input, Output, State, no_update, callback_context
import dash
import dash_bootstrap_components as dbc
import spotipy
import pandas as pd
import uuid
from database import fetch_all_song_data, get_cached_tracks
from spotify_api import create_playlist, add_to_playlist
from filter import deduplicate_tracks, get_filtered_songs, apply_filters
from export import make_alltime_playlist

from auth import (
    create_spotify_oauth,
    exchange_code_for_token,
    refresh_access_token,
    get_valid_token,
    save_token
)
from file_handler import parse_json
from newgui import cards_dashboard, create_track_card, process_records

# ------------------------------------------------------------------
#  Helper: automatically refresh expired Spotify tokens
# ------------------------------------------------------------------

# 2) Initialize Dash with Bootstrap
app = Dash(
    __name__,
    suppress_callback_exceptions=True,
    external_stylesheets=[
        dbc.themes.DARKLY,
        "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/5.15.3/css/all.min.css"
    ]
)
server = app.server

# 3) Custom index string for mobile & styling
app.index_string = """
<!DOCTYPE html>
<html>
  <head>
    {%metas%}
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Sortify</title>
    {%favicon%}{%css%}
    <style>
      html, body { margin:0; padding:0; width:100%; height:100%; overflow-x:hidden; }
      #_dash-app-content { width:100%; height:100%; }
      .card-hover:hover { transform: translateY(-5px); transition: transform 0.3s; }
      .spotify-button { background-color: #1DB954; color: white; border: none; padding: 10px 20px;
                       border-radius: 30px; font-weight: bold; transition: all 0.3s; }
      .spotify-button:hover { background-color: #1ED760; box-shadow: 0 4px 8px rgba(0,0,0,0.2); }
      .loading-overlay { position: fixed; top: 0; left: 0; width: 100%; height: 100%;
                         background: rgba(0,0,0,0.7); display: flex; justify-content: center;
                         align-items: center; z-index: 1000; }
      .d-none { display: none !important; }
    </style>
  </head>
  <body>
    {%app_entry%}
    <footer>{%config%}{%scripts%}{%renderer%}</footer>
  </body>
</html>
"""

GOOGLE_DARK_BG   = "#202124"
GOOGLE_DARK_TEXT = "#e8eaed"

# 4) Dark-mode toggle
dark_mode_toggle = html.Div([
    dcc.Checklist(
        id="mode-toggle",
        options=[{"label":"", "value":"dark"}],
        value=["dark"],
        inputStyle={"opacity":0,"position":"absolute"},
        labelStyle={"display":"inline-block","width":"60px","height":"28px",
                    "borderRadius":"30px","cursor":"pointer","padding":"0"},
        style={"margin":"0"}
    ),
    html.Div(id="mode-label", style={"position":"absolute","top":"6px","left":"12px",
                                     "fontSize":"12px","fontWeight":"600","color":"#e8eaed"}),
    html.Div(id="toggle-knob", style={
        "position":"absolute","top":"4px","left":"32px","width":"20px","height":"20px",
        "borderRadius":"50%","backgroundColor":"#fff",
        "boxShadow":"1px 1px 4px rgba(0,0,0,0.2)","transition":"left 0.3s ease"
    })
], id="toggle-container", style={
    "position":"absolute","top":"22px","right":"30px","width":"60px","height":"28px",
    "borderRadius":"30px","backgroundColor":GOOGLE_DARK_BG
})

# 5) Navbar
def navbar(dark_mode=False):
    return dbc.Navbar(
        dbc.Container([
            dbc.Row([
                dbc.Col(html.A("Sortify", href="/",
                               style={"fontWeight":"600","fontSize":"24px",
                                      "color":"#fff" if dark_mode else "#000",
                                      "textDecoration":"none"}),
                        width=3),
                dbc.Col([
                    dbc.Nav([
                        dbc.NavItem(dbc.NavLink("Home", href="/", active="exact")),
                        dbc.NavItem(dbc.NavLink("About", href="/about", active="exact")),
                    ], navbar=True)
                ], width=6, className="d-flex justify-content-center"),
                dbc.Col(width=3)
            ], className="w-100")
        ]),
        color="dark" if dark_mode else "light",
        dark=dark_mode,
        className="mb-4"
    )

# 6) Layouts
def homepage_layout(dark_mode=False):
    bg, text = (GOOGLE_DARK_BG, GOOGLE_DARK_TEXT) if dark_mode else ("#fff", "#000")
    auth_url = create_spotify_oauth().get_authorize_url()
    return html.Div([
        navbar(dark_mode),
        dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H1("View Your Spotify History",
                            className="text-center mt-5 mb-4", style={"color":text}),
                    html.P("Upload your Spotify history ZIP file or connect with your account",
                           className="text-center text-muted mb-5"),
                    dbc.Card([
                        dbc.CardBody([
                            html.H4("Step 1: Upload Your Data", className="card-title mb-3"),
                            dcc.Upload(
                                id="upload-zip",
                                children=html.Div([
                                    html.I(className="fas fa-cloud-upload-alt fa-2x mb-2"),
                                    html.Div("Drag & Drop"),
                                    html.Div("or Click to Select")
                                ], className="text-center"),
                                style={"border":"2px dashed #aaa","borderRadius":"15px","padding":"30px",
                                       "cursor":"pointer","transition":"all 0.3s"},
                                className="mb-3"
                            ),
                            html.Div(id="upload-output", className="mt-3 text-center")
                        ])
                    ], className="mb-4 shadow", style={"borderRadius":"15px"}),
                    dbc.Card([
                        dbc.CardBody([
                            html.H4("Step 2: Connect with Spotify", className="card-title mb-3"),
                            html.P("We need access to your Spotify account for enhanced visualizations & playlist creation."),
                            html.Div([
                                html.A(
                                    dbc.Button([
                                        html.I(className="fab fa-spotify mr-2"),
                                        "Login with Spotify"
                                    ], color="success", className="spotify-button"),
                                    href=auth_url
                                )
                            ], className="text-center mt-4"),
                            html.Div(id="login-status", className="mt-3 text-center")
                        ])
                    ], className="shadow", style={"borderRadius":"15px"}),
                    # Add manual token entry for testing
                    dbc.Card([
                        dbc.CardBody([
                            html.H4("Manual Token Entry (For Testing)", className="card-title mb-3"),
                            dbc.Input(id="manual-token", placeholder="Enter a Spotify access token", type="text"),
                            dbc.Button("Set Token", id="set-token-btn", color="primary", className="mt-2")
                        ])
                    ], className="mt-3 shadow", style={"borderRadius":"15px"})
                ], width=8, class_name="offset-2 col-lg-6 offset-lg-3")
            ])
        ], fluid=True)
    ], style={"backgroundColor":bg,"minHeight":"100vh","width":"100vw"})

# 7) About & 404 layouts
def about_layout(dark_mode=False):
    bg, text = (GOOGLE_DARK_BG, GOOGLE_DARK_TEXT) if dark_mode else ("#fff", "#000")
    return html.Div([
        navbar(dark_mode),
        dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.H1("About Sortify", className="text-center mb-4", style={"color": text}),
                    dbc.Card([
                        dbc.CardBody([
                            html.H3("What is Sortify?", className="mb-3"),
                            html.P([
                                "Sortify is a powerful tool designed to help you visualize and explore your Spotify listening habits in depth. ",
                                "Using your personal streaming history data, Sortify creates insightful visualizations and analytics that reveal patterns in your music taste over time. ",
                                "Discover your most-played artists, favorite genres, listening trends by time of day, and how your music preferences have evolved over months or years."
                            ]),
                            
                            html.Hr(className="my-4"),
                            
                            html.H3("Why We Created Sortify", className="mb-3"),
                            html.P([
                                "As music enthusiasts ourselves, we wanted to dive deeper into our listening patterns than what Spotify's year-end reviews provide. ",
                                "We believe your music history tells a unique story about you - showing not just what you listen to, but when and how your tastes change over time. ",
                                "Sortify was built to give you ownership of this data and help you explore the soundtrack of your life in a meaningful way."
                            ]),
                            
                            html.Hr(className="my-4"),
                            
                            html.H3("How to Use Sortify", className="mb-3"),
                            html.P([
                                html.Strong("1. Request Your Data: "), 
                                "Go to your Spotify account settings and request your personal data. Spotify will email you a download link within a few days.",
                                html.Br(), html.Br(),
                                
                                html.Strong("2. Upload Your Data: "), 
                                "Once you receive your data from Spotify, upload the ZIP file to Sortify. We'll process your streaming history and prepare it for analysis.",
                                html.Br(), html.Br(),
                                
                                html.Strong("3. Connect Your Account: "), 
                                "Linking your Spotify account enables powerful features like creating playlists directly from your insights, discovering track details, and accessing rich metadata about your listening history.",
                                html.Br(), html.Br(),
                                
                                html.Strong("4. Explore Your Listening Habits: "), 
                                "Dive into interactive visualizations showing your top artists, most-played tracks, listening patterns by time and day, and how your preferences have changed over time.",
                                html.Br(), html.Br(),
                                
                                html.Strong("5. Create Custom Playlists: "), 
                                "Turn your insights into action by creating personalized playlists based on your discoveries - like your top tracks from a specific period, songs from a genre you've been exploring, or rediscovering forgotten favorites."
                            ]),
                            
                            html.Hr(className="my-4"),
                            
                            html.H3("Key Features", className="mb-3"),
                            html.Div([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div([
                                            html.I(className="fas fa-chart-bar fa-2x mb-2", style={"color": "#1DB954"}),
                                            html.H5("Interactive Visualizations"),
                                            html.P("Explore your listening history through intuitive, interactive charts and graphs.")
                                        ], className="text-center mb-4")
                                    ], width=12, md=4),
                                    dbc.Col([
                                        html.Div([
                                            html.I(className="fas fa-music fa-2x mb-2", style={"color": "#1DB954"}),
                                            html.H5("Playlist Generation"),
                                            html.P("Create custom playlists based on your listening patterns and preferences.")
                                        ], className="text-center mb-4")
                                    ], width=12, md=4),
                                    dbc.Col([
                                        html.Div([
                                            html.I(className="fas fa-calendar-alt fa-2x mb-2", style={"color": "#1DB954"}),
                                            html.H5("Time Analysis"),
                                            html.P("See how your music tastes have evolved over days, months, and years.")
                                        ], className="text-center mb-4")
                                    ], width=12, md=4)
                                ]),
                                dbc.Row([
                                    dbc.Col([
                                        html.Div([
                                            html.I(className="fas fa-user-circle fa-2x mb-2", style={"color": "#1DB954"}),
                                            html.H5("User Profiles"),
                                            html.P("Get a comprehensive view of your unique music personality and preferences.")
                                        ], className="text-center mb-4")
                                    ], width=12, md=4),
                                    dbc.Col([
                                        html.Div([
                                            html.I(className="fas fa-lightbulb fa-2x mb-2", style={"color": "#1DB954"}),
                                            html.H5("Music Insights"),
                                            html.P("Discover patterns and trends you never knew existed in your listening habits.")
                                        ], className="text-center mb-4")
                                    ], width=12, md=4),
                                    dbc.Col([
                                        html.Div([
                                            html.I(className="fas fa-moon fa-2x mb-2", style={"color": "#1DB954"}),
                                            html.H5("Dark Mode"),
                                            html.P("Customize your experience with light and dark themes for comfortable viewing.")
                                        ], className="text-center mb-4")
                                    ], width=12, md=4)
                                ])
                            ]),
                            
                            html.Hr(className="my-4"),
                            
                            html.H3("Privacy & Data Security", className="mb-3"),
                            html.P([
                                "Your privacy is our top priority. Sortify processes your Spotify data locally in your browser - your listening history never leaves your device or gets stored on our servers. ",
                                "When you connect your Spotify account, we only request the minimum permissions necessary to create playlists and enhance your experience. ",
                                "We never share, sell, or analyze your personal data. Sortify is designed as a personal tool for your eyes only, giving you complete control over your music data."
                            ]),
                            
                            html.Hr(className="my-4"),
                            
                            html.H3("Future Plans", className="mb-3"),
                            html.P([
                                "Sortify is constantly evolving with new features and improvements. Here's what we're working on:",
                                html.Br(), html.Br(),
                                html.Ul([
                                    html.Li("Genre analysis to track your exploration across musical styles"),
                                    html.Li("Advanced playlist generators with smart filtering capabilities"),
                                    html.Li("Social sharing options to compare stats with friends"),
                                    html.Li("Enhanced visualization options and customizable dashboards"),
                                    html.Li("Audio feature analysis to identify your preferences in tempo, energy, and more")
                                ])
                            ]),
                            
                            html.Hr(className="my-4"),
                            
                            html.H3("Get in Touch", className="mb-3"),
                            html.P([
                                "We'd love to hear your feedback and suggestions for Sortify! Reach out to us at ",
                                html.A("hello@sortifyapp.com", href="mailto:hello@sortifyapp.com"),
                                " or connect with us on social media:",
                                html.Br(), html.Br(),
                                html.Div([
                                    html.A(html.I(className="fab fa-twitter fa-2x mx-2"), href="#", style={"color": "#1DB954"}),
                                    html.A(html.I(className="fab fa-github fa-2x mx-2"), href="#", style={"color": "#1DB954"}),
                                    html.A(html.I(className="fab fa-instagram fa-2x mx-2"), href="#", style={"color": "#1DB954"})
                                ], className="text-center")
                            ]),
                            
                            html.Hr(className="my-4"),
                            
                            html.Div([
                                "Made with ",
                                html.I(className="fas fa-heart", style={"color": "#1DB954"}),
                                " for music lovers everywhere"
                            ], className="text-center text-muted mt-4")
                        ])
                    ], className="shadow-sm", style={"borderRadius": "15px"})
                ], width=10, class_name="offset-1 col-lg-8 offset-lg-2")
            ])
        ], fluid=True)
    ], style={"backgroundColor": bg, "minHeight": "100vh", "width": "100vw"})

# 8) App layout
app.layout = lambda: html.Div([
    dcc.Location(id="url", refresh=False),
    dcc.Loading(id="loading", type="circle", fullscreen=True,
                style={"backgroundColor":"rgba(0,0,0,0.7)"}),
    html.Div([
        html.Div([
            html.I(className="fas fa-spinner fa-spin fa-3x text-success"),
            html.Div("Processing...", className="mt-3 text-light")
        ], className="text-center")
    ], id="loading-overlay", className="loading-overlay d-none"),
    dcc.Store(id="token-store", data=None, storage_type="local"),
    dcc.Store(id="mode-store", data=True, storage_type="local"),
    dcc.Store(id="loading-store", data=False),
    dcc.Store(id="show-dashboard", data=False, storage_type="local"),
    dcc.Store(id="debug-log", data={"uploads": 0, "auths": 0}, storage_type="local"),
    dcc.Store(id="token-cleared-once", data=False, storage_type="session"),
    dcc.Store(id="session-cleared-once", data=False, storage_type="session"),
    dcc.Store(id="session-id-store", data=None, storage_type="session"),
    dark_mode_toggle,
    html.Div(homepage_layout(True), id="page-content")
])

app.validation_layout = html.Div([
    dcc.Location(id="url"),
    html.Div(id="page-content"),

    # Stores
    dcc.Store(id="token-store"),
    dcc.Store(id="mode-store"),
    dcc.Store(id="loading-store"),
    dcc.Store(id="show-dashboard"),
    dcc.Store(id="debug-log"),
    dcc.Store(id="token-cleared-once"),
    dcc.Store(id="session-cleared-once"),
    dcc.Store(id="session-id-store"),

    # Loading overlay
    html.Div(id="loading-overlay"),

    # Dark mode toggle elements
    html.Div(id="toggle-container"),
    dcc.Checklist(id="mode-toggle"),
    html.Div(id="mode-label"),
    html.Div(id="toggle-knob"),

    # Upload
    dcc.Upload(id="upload-zip"),
    html.Div(id="upload-output"),

    # Login status
    html.Div(id="login-status"),

    # Manual token input
    dcc.Input(id="manual-token"),
    html.Button(id="set-token-btn"),

    # Dashboard components (safe fallback)
    html.Div(id="track-cards-container"),
    dcc.Input(id="track-search"),
    dcc.Dropdown(id="sort-by"),
    html.Button(id="show-more-btn"),
    dcc.DatePickerSingle(id="pm-date-start"),
    dcc.DatePickerSingle(id="pm-date-end"),
    dcc.Checklist(id="pm-all"),
    dcc.Input(id="pm-name"),
    dcc.Checklist(id="pm-ignore"),
    dcc.Dropdown(id="pm-artists"),
    dcc.Checklist(id="pm-public"),
    html.Button(id="pm-create"),
])


# 9) File upload parsing callback
@app.callback(
    [Output("upload-output", "children"),
     Output("loading-store", "data", allow_duplicate=True),
     Output("session-id-store", "data")],
    Input("upload-zip", "contents"),
    [State("upload-zip", "filename"),
     State("debug-log", "data"),
     State("token-store", "data")],
    prevent_initial_call=True
)
def parse_upload(contents, filename, debug, token_info):
    if not contents:
        return "", False, no_update

    try:
        content_type, content_string = contents.split(",")
        decoded = base64.b64decode(content_string)

        with tempfile.TemporaryDirectory() as tmpdir:
            zip_path = os.path.join(tmpdir, "upload.zip")
            with open(zip_path, "wb") as f:
                f.write(decoded)

            with zipfile.ZipFile(zip_path, "r") as zip_ref:
                zip_ref.extractall(tmpdir)

            # ✅ Pass extracted folder path to your parse_json()
            session_id = str(uuid.uuid4())
            records = parse_json(tmpdir, session_id, token=token_info)

        if not records:
            print("❌ No valid JSON found in ZIP")
            return html.Div("❌ No valid JSON found in ZIP.", style={"color": "orange"}), False, no_update

        msg = html.Div(f"✅ Parsed {len(records)} records from {filename}", style={"color": "green"})
        print(f"[DEBUG] Upload complete. Returning session_id: {session_id}")
        return msg, False, session_id

    except Exception as e:
        print(f"❌ Error processing upload: {str(e)}")
        traceback.print_exc()
        return html.Div(f"❌ Error: {e}", style={"color":"red"}), False, no_update

# 10) Manual token entry callback
@app.callback(
    Output("token-store", "data", allow_duplicate=True),
    Input("set-token-btn", "n_clicks"),
    State("manual-token", "value"),
    prevent_initial_call=True
)
def set_manual_token(n_clicks, token_value):
    if n_clicks and token_value:
        token_dict = {"access_token": token_value}
        print(f"Manual token set: {token_value[:10]}...")
        return token_dict
    return no_update

# 11) Enhanced Spotify OAuth handler
@app.callback(
    [Output("token-store", "data", allow_duplicate=True),
     Output("login-status", "children"),
     Output("loading-store", "data", allow_duplicate=True),
     Output("debug-log", "data", allow_duplicate=True)],
    [Input("url", "pathname"),
     Input("url", "search")],
    [State("debug-log", "data")],
    prevent_initial_call=True
)
def handle_spotify_callback(path, search, debug):
    print(f"DEBUG: URL path = {path}, has search params: {'Yes' if search else 'No'}")
    
    if path == "/callback" and search:
        print(f"AUTH DEBUG: Callback triggered with search: {search[:50]}...")
        
        try:
            params = parse_qs(search.lstrip("?"))
            if "error" in params:
                return None, html.Div(f"❌ {params['error'][0]}", style={"color":"red"}), False, debug
            
            code = params["code"][0]
            print(f"AUTH DEBUG: Got code: {code[:10]}...")
            
            try:
                token_dict = exchange_code_for_token(code)
                token_dict["expires_at"] = int(time.time()) + token_dict["expires_in"]
                
                save_token(token_dict)

                print(f"AUTH DEBUG: Used direct exchange - got token keys: {token_dict.keys()}")
            except Exception as direct_error:
                print(f"AUTH DEBUG: Direct exchange failed: {str(direct_error)}")
                
                mgr = create_spotify_oauth()
                token_dict = mgr.get_access_token(code)
                print(f"AUTH DEBUG: Used SpotifyOAuth - got token type: {type(token_dict)}")
            
            if isinstance(token_dict, str):
                token_dict = {"access_token": token_dict}
            
            print(f"AUTH DEBUG: Token keys: {token_dict.keys()}")
            
            sp = spotipy.Spotify(auth=token_dict["access_token"])
            user = sp.current_user()
            
            print(f"✅ Successfully authenticated as: {user['display_name']}")
            
            # Update debug info
            new_debug = dict(debug) if debug else {}
            new_debug["auth_success"] = True
            new_debug["username"] = user["display_name"]
            
            return token_dict, html.Div(f"✅ Logged in as {user['display_name']}", style={"color":"green"}), False, new_debug
        except Exception as e:
            print(f"❌ Authentication error: {str(e)}")
            traceback.print_exc()
            
            # Update debug info
            new_debug = dict(debug) if debug else {}
            new_debug["auth_error"] = str(e)
            
            return None, html.Div(f"❌ Auth error: {str(e)}", style={"color":"red"}), False, new_debug
    
    return no_update, no_update, no_update, no_update

# 12) Dashboard flag setter
@app.callback(
    Output("show-dashboard", "data"),
    [Input("token-store", "data"),
     Input("session-id-store", "data")],
    prevent_initial_call=True
)
def set_dashboard_flag(token, session_id):
    """Set dashboard flag when both token and session ID are available."""
    has_token = bool(token and isinstance(token, dict) and token.get("access_token"))
    has_session = bool(session_id)

    print(session_id)
    print(f"✅ Checking requirements:")
    print(f"  - Session ID: {'Present' if has_session else 'Missing'}")
    print(f"  - Token: {'Available' if has_token else 'Missing'}")
    

    if has_session and has_token:
        print("🚩 Setting dashboard flag TRUE")
        return True
    return False

@app.callback(
        Output("show-dashboard", "data", allow_duplicate=True),
        Input("url","pathname"),
        prevent_initial_call=True
)
def clear_dashboard_flag(path):
    if path == "/dashboard":
        return False
    return no_update


# 13) Force redirect to dashboard
@app.callback(
    Output("url", "pathname", allow_duplicate=True),
    Input("show-dashboard", "data"),
    State("url", "pathname"),
    prevent_initial_call=True
)
def redirect_when_ready(show_dashboard, current_path):
    """Redirect to dashboard when flag is set."""
    if show_dashboard and current_path != "/dashboard":
        print("🚀 Redirecting to dashboard")
        return "/dashboard"
    elif current_path == "/callback":
        return "/"
    return no_update

# 14) Page renderer
@app.callback(
    [Output("page-content", "children"),
     Output("mode-store", "data")],
    [Input("url", "pathname"),
     Input("token-store", "data"),
     Input("show-dashboard", "data"),
     Input("mode-toggle", "value")],
    [State("mode-store", "data"),
     State("session-id-store", "data")],
    prevent_initial_call=True
)
def render_page(path, token_info, show_dashboard, mode_vals, stored_mode, session_id):
    dark = "dark" in (mode_vals or []) or stored_mode

    if path == "/dashboard":
        valid_token = get_valid_token(token_info)
        if valid_token and session_id:
            print("[DEBUG] Entering cards_dashboard, session_id:", session_id)
            return cards_dashboard(session_id, valid_token, dark), dark
        else:
            print("[DEBUG] Missing session_id on dashboard load, returning homepage")
            return homepage_layout(dark), dark

    if path == "/about":
        return about_layout(dark), dark

    return homepage_layout(dark), dark


# 15) Dark-mode styling callbacks
@app.callback(
    [Output("toggle-knob", "style"),
     Output("mode-label", "children"),
     Output("mode-label", "style")],
    Input("mode-toggle", "value"),
    prevent_initial_call=True
)
def update_toggle(vals):
    dark = "dark" in (vals or [])
    knob = {"position":"absolute", "top":"4px", "left":("36px" if dark else "4px"),
            "width":"20px", "height":"20px", "borderRadius":"50%", "backgroundColor":"#fff",
            "boxShadow":"1px 1px 4px rgba(0,0,0,0.2)", "transition":"left 0.3s ease"}
    lbl = {"position":"absolute", "top":"6px", "left":("8px" if dark else "24px"),
           "fontSize":"12px", "fontWeight":"600", "color":("#e8eaed" if dark else "#000")}
    return knob, ("Dark" if dark else "Light"), lbl

@app.callback(
    Output("toggle-container", "style"),
    Input("mode-toggle", "value"),
    State("toggle-container", "style"),
    prevent_initial_call=True
)
def update_toggle_bg(vals, st):
    new = {**st, "backgroundColor":(GOOGLE_DARK_BG if "dark" in (vals or []) else "#f0f0f0")}
    return new

@app.callback(
    Output("loading-overlay", "className"),
    Input("loading-store", "data"),
    prevent_initial_call=True
)
def toggle_loading_overlay(loading):
    return "loading-overlay" if loading else "loading-overlay d-none"


@app.callback(
        Output("track-cards-container", "children"),
        [Input("track-search", "value"),
         Input("sort-by", "value"),
         Input("show-more-btn", "n_clicks")],
        [State("session-id-store", "data"),
         State("token-store", "data")]
    )
def update_track_cards(search_term, sort_by, n_clicks, session_id, token):
    if not session_id:
        return []
    records = fetch_all_song_data(session_id)
    cover_cache = get_cached_tracks()  # ✅ Add this line
    stats, tracks_info = process_records(records, token, cover_cache)
    # Search filtering
    if search_term:
        search_term = search_term.lower()
        stats = {k: v for k, v in stats.items() if search_term in k[0].lower() or search_term in k[1].lower()}
        tracks_info = {k: v for k, v in tracks_info.items() if k in stats}
    # Sorting
    if sort_by == "plays":
        items = sorted(stats.items(), key=lambda x: x[1]["plays"], reverse=True)
    elif sort_by == "streams":
        items = sorted(stats.items(), key=lambda x: x[1]["streams"], reverse=True)
    else:
        items = sorted(stats.items(), key=lambda x: x[1]["ms_total"], reverse=True)
    num_cards = 20 + (n_clicks or 0) * 20
    top_items = items[:num_cards]
    return [
        create_track_card(
            track=tracks_info[k]["track"],
            artist=tracks_info[k]["artist"],
            album=tracks_info[k]["album"],
            cover_url=tracks_info[k]["cover_url"],
            stats=v,
            dark_mode=True
        ) for k, v in top_items
    ]

@app.callback(
    [Output("pm-date-start", "disabled"),
     Output("pm-date-end", "disabled")],
    [Input("pm-all", "value")]
)
def toggle_date_pickers(all_time):
    disabled = "all" in (all_time or [])
    return disabled, disabled

@app.callback(
    Output("pm-create", "disabled"),
    [Input("pm-name", "value")]
)
def validate_playlist_creation(name):
    return not bool(name)
print("[DEBUG] Callback registered")

@app.callback(
Output("pm-create", "children"),
[Input("pm-create", "n_clicks")],
[State("pm-name", "value"),
State("pm-all", "value"),
State("pm-date-start", "date"),
State("pm-date-end", "date"),
State("pm-ignore", "value"),
State("pm-artists", "value"),
State("pm-public", "value"),
State("session-id-store", "data"),
State("token-store", "data")])

def create_spotify_playlist(n_clicks, name, all_time, start_date, end_date, ignore_option, artists, is_public, session_id, token):
    if not n_clicks or not session_id:
        return "Create Playlist"
    try:
        token = get_valid_token(token)
        if not token or not token.get("access_token"):
            return "Not Logged In"

        playlist_id = create_playlist(token, name, public=is_public)
        if playlist_id:
            success = make_alltime_playlist(session_id, playlist_id, token)
            return "Playlist Created!" if success else "Error Adding Songs"
        return "Error Creating Playlist"
    except Exception as e:
        print(f"[ERROR] Playlist creation failed: {e}")
        return "Playlist Error"

# 16) Auth flow debugging
@app.callback(
    Output("url", "pathname", allow_duplicate=True),
    Input("debug-log", "data"),
    prevent_initial_call=True
)
def debug_auth_flow(debug):
    if debug and debug.get("auth_success"):
        print(f"🔑 AUTH SUCCESS: User {debug.get('username')} logged in")
    return no_update

def check_environment():
    """Check for common environment issues"""
    issues = []
    
    if not os.getenv("SPOTIFY_CLIENT_ID"):
        issues.append("- SPOTIFY_CLIENT_ID is missing in environment variables")
    if not os.getenv("SPOTIFY_CLIENT_SECRET"):
        issues.append("- SPOTIFY_CLIENT_SECRET is missing in environment variables")
    if not os.getenv("SPOTIFY_REDIRECT_URI"):
        issues.append("- SPOTIFY_REDIRECT_URI is missing in environment variables")
    
    redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI", "")
    if "callback" not in redirect_uri:
        issues.append(f"- SPOTIFY_REDIRECT_URI ({redirect_uri}) should include 'callback'")
    
    current_dir = os.path.dirname(os.path.abspath(__file__))
    newgui_path = os.path.join(current_dir, "newgui.py")

    if not os.path.exists(newgui_path):
        issues.append("- newgui.py file is missing")
        return issues
    

if __name__ == "__main__":
    env_issues = check_environment()
    if env_issues:
        print("\n⚠️ ENVIRONMENT ISSUES DETECTED:")
        for issue in env_issues:
            print(issue)
        print("\nPlease fix these issues for optimal functionality.\n")

    redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI", "unknown")
    print(f"🔗 Spotify Redirect URI: {redirect_uri}")
    print("🔄 Update your Spotify Developer Dashboard to include this URI")
    print("🌐 Starting server at http://0.0.0.0:8050\n")

    app.run(debug=True, host="0.0.0.0", port=8050)