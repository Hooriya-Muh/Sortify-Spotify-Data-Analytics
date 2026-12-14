# Sortify

## What is Sortify?

Sortify is a Python-based tool designed to analyze and explore your Spotify listening history. It processes JSON history files, calculates engagement metrics, and provides Spotify Wrapped-style insights and playlists. With a full GUI-based web app (Dash), users can filter, sort, and visualize their listening habits through an interactive interface. Sortify seamlessly integrates with the Spotify API, allowing users to generate playlists and gain deeper insights into their music preferences.


## 📖 Table of Contents

- [Features](#-features)
- [Usage](#-usage)
  - [Launching the Web App](#️-launching-the-web-app)
  - [Using the GUI to View Listening History](#-using-the-gui-to-view-listening-history)
  - [Generating Playlists](#-generating-playlists)
- [File Structure](#-file-structure)
- [File Descriptions](#-file-descriptions)
- [Engagement Score & Wrapped Streaming Criteria](#-engagement-score--wrapped-streaming-criteria)
- [Contributors](#-contributors)
- [License](#-license)


## 🚀 Features

- Filter and sort your Spotify listening history by year, month, artist, or album.
- Generate Wrapped-style insights, including top songs, top artists, and total listening time.
- Explore your listening history with an interactive web-based dashboard.
- Export curated playlists directly to your Spotify account with API integration.

## 🛠 Usage

### ▶️ Launching the Web App

```bash
pending website
```
Open the provided URL in your browser to access the application.

### 💻 Using the GUI to View Listening History

- First you need to request your extended streaming history via [https://www.spotify.com/us/account/privacy/](https://www.spotify.com/us/account/privacy/).
- Scroll to "Download your data"  and select only extended streaming history, uncheck account data. This process may take 30 days but usually its less.
- Once obtained, upload JSON files containing your Spotify history using the "Upload Data" button.
- Sort by play count, listening time, or engagement score.

### 🎵 Generating Playlists

- Playlists are created based on an engagement score, which measures how much of a song you actually listened to relative to its total length. This helps prioritize songs that were truly enjoyed rather than just briefly played.
- Login to Spotify and allow access for Sortify to create playlists.
- Select the filters to choose the songs that you want the playlist to only have. 
- Use the "Generate Playlist" button to create a custom playlist from your filtered songs.
- The playlist is automatically exported to Spotify via API integration.


## 📁 File Structure

```bash
Sortify/
│── gui.py
│── file_handler.py
│── database.py
│── filter.py
│── export.py
│── auth.py
│── spotify_api.py
│── wrapped.py
│── upload_page.py
│── spotify_gui_prototype.py
```

## 📂 File Descriptions

| File                   | Description |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `gui.py`               | The front-end of Sortify, where users interact with their listening history through an easy-to-use dashboard. Upload history, apply filters, and export playlists all in one place. |
| `file_handler.py`      | Reads and processes Spotify history files, extracting song details, timestamps, and play counts. Ensures data is clean and structured before being stored. |
| `database.py`          | Stores processed listening data using SQLite. Enables fast retrieval and filtering without having to reprocess JSON files every time. |
| `filter.py`            | Applies user-defined filters, such as year, artist, album, and play count, allowing for a personalized music analysis experience. |
| `export.py`            | Creates playlists from filtered songs based on their engagement score, ensuring the most meaningful songs are included. Exports playlists directly to Spotify without duplicates. |
| `auth.py`              | Manages the secure authentication process using Spotify OAuth, ensuring user data protection while granting playlist access. |
| `spotify_api.py`       | Connects Sortify to Spotify’s API to fetch metadata, retrieve audio features (like tempo and energy), and create or modify playlists. |
| `wrapped.py`           | Generates an annual summary of listening habits, similar to Spotify Wrapped, showcasing top songs, favorite artists, and total listening time. |
| `upload_page.py`       | Manages the page where users can upload their Spotify listening history JSON files, handling file input and processing. |
| `spotify_gui_prototype.py` | Provides the initial prototype for the Sortify GUI, allowing users to interact with their data in a basic form before further development and improvements. |


## 📊 Engagement Score & Wrapped Streaming Criteria

Sortify follows Spotify’s official streaming metric, where a song is considered streamed if it is played for at least 30 seconds. This ensures that Wrapped-style insights accurately reflect songs that were meaningfully played rather than just briefly skipped.

The engagement score helps determine how much of a song was actually listened to, prioritizing tracks that were meaningfully played in playlist generation.

### Formula

$$
E_{score} = \frac{P_{streams}}{S_{streams} \times S_{length}}
$$

### Variables

- **E<sub>score</sub>** – A measure of how much of a song was truly listened to, factoring in both play duration and the number of times it was streamed.
- **P<sub>streams</sub>** – The total time (in milliseconds) a song has been actively played.
- **S<sub>streams</sub>** – The number of times a song was played (streams).
- **S<sub>length</sub>** – The full duration of the song in milliseconds, used for engagement calculations.

This formula ensures that songs which were played more frequently and listened to for a higher percentage of their duration are prioritized when generating playlists.

## 👥 Contributors

- Matthew Estrada
- Kruthika Gowda
- Hooriya Muhammad

## 📝 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
