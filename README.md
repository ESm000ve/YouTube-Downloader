<div align="center">
  <img src="static/logo.png" alt="YouTube Downloader Logo" width="120" />

  <h1>YouTube Downloader</h1>
  <p><strong>A premium Material Design 3 video and audio downloader built on yt-dlp.</strong></p>

  <p>
    <a href="#features">Features</a> •
    <a href="#the-ux-case-study">UX Case Study</a> •
    <a href="#installation">Installation</a> •
    <a href="#architecture">Architecture</a>
  </p>
</div>

---

<div align="center">
  <!-- Replace this with a real screenshot of the app -->
  <img src="docs/screenshots/playlist-download.png" alt="Playlist Download State" onerror="this.src='https://placehold.co/800x400/1e1e1e/ececec.png?text=Playlist+Download+State'"/>
</div>

<div align="center">
  <!-- Second screenshot showing the options panel or a playlist downloading -->
  <img src="docs/screenshots/hero-dark.png" alt="App Interface Dark Mode" onerror="this.src='https://placehold.co/1000x550/1e1e1e/ececec.png?text=App+Screenshot+Here'"/>
</div>

---

## Core Features

- ⚡️ **Real-time Engine:** See your ETA, transfer speed, and current processing state instantly. 
- 🎨 **Material Design 3:** fully fledged dynamic theme support (Light, Dark, and System modes) utilizing M3 design semantic coloring and elevation paradigms.
- 📺 **4K Video & Audio-Only:** Download in the highest available quality with an easy toggle.
- 📚 **Advanced Playlist Controls:** Easily filter playlists by ranges, keywords, or manually check/uncheck videos.
- 🧠 **AI-Assisted (Optional):** Plug in a Gemini API key to unlock one-sentence video insights, playlist-wide summaries, and smart filename re-formatting.

---

## Design System & Information Architecture

- **Design System (Material 3)**: Implements M3 principles including a tonal color system built around surface elevation, clear component hierarchy, and responsive motion principles.
- **Information Architecture**: Structured around a progressive, two-column responsive grid:
  - **Left Column**: Real-time context containing video previews, dynamic playlist details, active download progress, and history.
  - **Right Column**: Persistent configuration panel holding the destination path, format/quality selectors, and advanced options, ensuring users never lose track of their settings while dealing with downloads.

---

## Installation 

### Prerequisites
- **Python 3.9+**
- **[FFmpeg](https://ffmpeg.org/)** (Required for merging video tracks and extracting high-quality audio).
- **Node.js** (Optional, but required by `yt-dlp` to fetch the highest-quality streams).

### Setup

```bash
git clone <your-repository-url>
cd youtube-downloader

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate      # macOS/Linux
.venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt
```

### Running the App

```bash
python app.py
```
The app will automatically launch in your default browser at `http://127.0.0.1:5001`. For ease of use, you can also use `run.bat` (Windows) or `./run.sh` (Mac/Linux).

---

## Tech Stack & Architecture

- **Frontend:** Vanilla JS, CSS (Material UI paradigms without the bloat of a framework).
- **Backend:** Python + Flask (lightweight API + SSE for real-time progress streaming).
- **Engine:** `yt-dlp` (Stream extraction) and `FFmpeg` (Post-processing/Merges).
- **Persistence:** Local JSON configuration handled via `platformdirs`. 

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
