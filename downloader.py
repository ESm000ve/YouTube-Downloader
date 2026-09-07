import yt_dlp
import os
import shutil
import subprocess
import logging
from utils import sanitize_filename, create_directory


class QuietLogger:
    """
    A logger that routes all yt-dlp messages through Python's standard logging
    instead of writing directly to stderr/stdout.
    This prevents OSError [Errno 22] on Windows when Flask redirects streams.
    """
    def debug(self, msg):
        # yt-dlp prefixes debug-level prints with '[debug] '
        if msg.startswith('[debug] '):
            logging.debug(msg)
        else:
            logging.info(msg)

    def info(self, msg):
        logging.info(msg)

    def warning(self, msg):
        logging.warning(msg)

    def error(self, msg):
        logging.error(msg)


_cached_ffmpeg_path = None

def get_ffmpeg_path():
    global _cached_ffmpeg_path
    if _cached_ffmpeg_path is not None:
        return _cached_ffmpeg_path
        
    _cached_ffmpeg_path = shutil.which('ffmpeg')
    if not _cached_ffmpeg_path:
        fallbacks = ['/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg', '/usr/bin/ffmpeg']
        for p in fallbacks:
            if os.path.exists(p):
                _cached_ffmpeg_path = p
                break
                
    if not _cached_ffmpeg_path:
        try:
            subprocess.run(['ffmpeg', '-version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            _cached_ffmpeg_path = 'ffmpeg'
        except:
            pass
            
    return _cached_ffmpeg_path

def get_ydl_opts(format_type='video', quality='1080', audio_format='mp3', cookies_path=None, browser=None, output_dir='downloads'):
    """
    Constructs the yt-dlp options dictionary based on user preferences.
    """
    opts = {
        'outtmpl': f'{output_dir}/%(title)s.%(ext)s',
        'noplaylist': True,  # We handle playlists manually
        'quiet': True,
        'no_warnings': True,
    }

    # Authentication
    if cookies_path:
        opts['cookiefile'] = cookies_path
    elif browser:
        opts['cookiesfrombrowser'] = (browser, ) # tuple required

    # Format Selection
    if format_type == 'audio':
        opts['format'] = 'bestaudio/best'
        opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': audio_format,
            'preferredquality': '192',
        }]
    else: # Video
        # We prefer MP4/M4A but allow others and remux (convert causes less quality loss than re-encode, but we want container change)
        # Using 'bestvideo*+bestaudio/best' ensures we get the best quality, then we remux.
        # The specific constraints [ext=mp4] might be too strict if only VP9/WebM is available at high res.
        
        base_format = "bestvideo[height<={height}]+bestaudio/best[height<={height}]"
        
        if quality == '4k':
            opts['format'] = base_format.format(height=2160)
        elif quality == '1080':
            opts['format'] = base_format.format(height=1080)
        elif quality == '720':
            opts['format'] = base_format.format(height=720)
        elif quality == '480':
            opts['format'] = base_format.format(height=480)
        elif quality == '360':
            opts['format'] = base_format.format(height=360)
        else: # Best available
            opts['format'] = 'bestvideo+bestaudio/best'
        
        opts['merge_output_format'] = 'mp4'
        # Force remux to mp4 if the merger doesn't do it automatically
        opts['postprocessors'] = [{
            'key': 'FFmpegVideoRemuxer',
            'preferedformat': 'mp4',
        }]

    return opts

def fetch_info(url, opts):
    """
    Fetches video or playlist information without downloading.
    """
    # Always inject the quiet logger so yt-dlp never writes directly to stderr,
    # which causes OSError on Windows under Flask due to encoding issues.
    opts = dict(opts)
    opts.setdefault('logger', QuietLogger())
    with yt_dlp.YoutubeDL(opts) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
            return info
        except Exception as e:
            logging.error(f"Error fetching info: {e}")
            return None

def get_available_formats(url, cookies_path=None, browser=None):
    """
    Fetches and returns a list of dictionaries describing available formats.
    """
    opts = {
        'quiet': True,
        'no_warnings': True,
        'noplaylist': True,
        'logger': QuietLogger(),
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-us,en;q=0.5',
            'Sec-Fetch-Mode': 'navigate',
        },
    }
    if cookies_path: opts['cookiefile'] = cookies_path
    if browser: opts['cookiesfrombrowser'] = (browser, )
    opts['logger'] = QuietLogger()

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            formats = info.get('formats', [])
            
            if not formats:
                return []
                
            results = []
            for f in formats:
                vcodec = f.get('vcodec', 'none')
                acodec = f.get('acodec', 'none')
                height = f.get('height')
                ext = f.get('ext')
                
                classification = "combined"
                if vcodec == 'none' and acodec != 'none':
                    classification = "audio-only"
                elif vcodec != 'none' and acodec == 'none':
                    classification = "video-only"
                
                results.append({
                    'height': height,
                    'ext': ext,
                    'vcodec': vcodec,
                    'acodec': acodec,
                    'classification': classification,
                    'tbr': f.get('tbr', 0)
                })
            return results

    except Exception as e:
        print(f"Could not list formats: {e}")
        return []

def build_ydl_opts(format_type='video', quality='1080', audio_format='mp3', cookies_path=None, browser=None, output_dir='.', playlist_items=None, 
                      download_archive=None, retries=10, fragment_retries=10, resume=True, socket_timeout=20, limit_rate=None, sleep_interval=None, max_sleep_interval=None,
                      # New features
                      subs_enabled=False, subs_type=None, subs_langs='en', subs_format='vtt', subs_embed=False,
                      write_info_json=False, write_thumbnail=False, embed_thumbnail=False, write_metadata=True, split_chapters=False,
                      use_playlist_subfolder=False, download_transcript=False, is_single_video=False, custom_filename=None):
    """
    Constructs the yt-dlp options dictionary.
    """
    creator = '%(channel,uploader|Unknown Creator)s'
    
    filename_var = '%(title)s'
    if custom_filename:
        filename_var = custom_filename.replace('%', '%%')
        
    if use_playlist_subfolder:
        outtmpl_video = f'{output_dir}/{creator}/Playlists/%(playlist_title,playlist|Unnamed Playlist)s/{filename_var}.%(ext)s'
        outtmpl_thumb = f'{output_dir}/{creator}/Playlists/%(playlist_title,playlist|Unnamed Playlist)s/{filename_var}.%(ext)s'
        outtmpl_subs = f'{output_dir}/{creator}/Playlists/%(playlist_title,playlist|Unnamed Playlist)s/{filename_var}.%(ext)s'
    else:
        outtmpl_video = f'{output_dir}/{creator}/Videos/{filename_var}.%(ext)s'
        outtmpl_thumb = f'{output_dir}/{creator}/Thumbnails/{filename_var}.%(ext)s'
        outtmpl_subs = f'{output_dir}/{creator}/Transcripts/{filename_var}.%(ext)s'
    
    ffmpeg_path = get_ffmpeg_path()

    opts = {
        # Multi-template: route different file types to different folders
        'outtmpl': {
            'default': outtmpl_video,
            'thumbnail': outtmpl_thumb,
            'subtitle': outtmpl_subs,
        },
        'quiet': True,
        'verbose': False,
        'no_warnings': False,
        'ffmpeg_location': ffmpeg_path,
        'retries': retries,
        'fragment_retries': fragment_retries,
        'socket_timeout': socket_timeout,
        'ignoreerrors': 'only_download', # Skip failed videos in a playlist without crashing
        'noplaylist': False,  # Always allow playlist context
        'concurrent_fragment_downloads': 5, # Massive speedup for DASH streams
        'format_sort': ['res', 'fps', 'vcodec:vp9.2', 'vcodec', 'acodec'], # Better quality sorting
        # Browser impersonation to bypass YouTube 403 bot-detection
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-us,en;q=0.5',
            'Sec-Fetch-Mode': 'navigate',
        },
        # 'web' client provides separate high-res DASH streams (up to 4K).
        # It requires: (a) browser cookies for authentication, and
        # (b) a JS runtime (node) to solve YouTube's n-challenge.
        # 'mweb' is kept as fallback.
        'extractor_args': {
            'youtube': {
                'player_client': ['web', 'mweb'],
            }
        },
        # Use node.js to solve YouTube's JS n-challenge (required for web client DASH streams)
        'js_runtimes': {'node': {}},
        'remote_components': {'ejs': {'source': 'github'}},
        # Route all yt-dlp messages through Python logging to prevent
        # OSError on Windows when Flask redirects console streams.
        'logger': QuietLogger(),
    }
    
    if not is_single_video:
        opts['sleep_interval'] = 5
        opts['max_sleep_interval'] = 15
    
    if not resume:
        opts['overwrites'] = True # Approximate 'no-continue' which is default false in CLI but here we control overwrite
        # actually 'continueresume': True is default
    
    if limit_rate:
        opts['ratelimit'] = limit_rate

    # Playlist items
    if playlist_items:
        opts['playlist_items'] = playlist_items

    # Authentication
    # NOTE: The 'web' client requires browser cookies to access DASH streams above 360p.
    # Without them, YouTube's bot-detection limits quality for most videos.
    if cookies_path:
        opts['cookiefile'] = cookies_path
    elif browser:
        opts['cookiesfrombrowser'] = (browser, )

    # Archive / Duplicates
    if download_archive:
        opts['download_archive'] = download_archive
        opts['overwrites'] = False # no-overwrites

    # Subtitles
    if subs_enabled:
        if subs_type == 'manual':
            opts['writesubtitles'] = True
        elif subs_type == 'auto':
            opts['writeautomaticsub'] = True
        else:
            opts['writesubtitles'] = True
            opts['writeautomaticsub'] = True
        
        if subs_langs:
            if ',' in subs_langs:
                 opts['subtitleslangs'] = [l.strip() for l in subs_langs.split(',')]
            else:
                 opts['subtitleslangs'] = [subs_langs]

        if subs_format:
            opts['subtitlesformat'] = subs_format
        if subs_embed:
            opts['embedsubtitles'] = True

    # Transcript Download (separate from subtitle embedding)
    if download_transcript:
        opts['writesubtitles'] = True
        opts['writeautomaticsub'] = True  # Auto-generated if manual not available
        if subs_langs:
            if ',' in subs_langs:
                opts['subtitleslangs'] = [l.strip() for l in subs_langs.split(',')]
            else:
                opts['subtitleslangs'] = [subs_langs]
        else:
            opts['subtitleslangs'] = ['en']
        if subs_format:
            opts['subtitlesformat'] = subs_format
        else:
            opts['subtitlesformat'] = 'vtt'

    # Metadata & File Hygiene
    # Default to False unless explicit
    if write_info_json:
        opts['writeinfojson'] = True
    if write_thumbnail:
        opts['writethumbnail'] = True
    
    postprocessors = []

    # Format Selection logic update for merging
    if format_type == 'audio':
        opts['format'] = 'bestaudio/best'
        postprocessors.append({
            'key': 'FFmpegExtractAudio',
            'preferredcodec': audio_format,
            'preferredquality': '192',
        })
    else: # Video
        # iOS client provides reliable streams; use flexible format selectors
        if quality == '4k':
            fmt = "bv*[height<=2160]+ba/bestvideo[height<=2160]+bestaudio/best"
        elif quality == '1080':
            fmt = "bv*[height<=1080]+ba/bestvideo[height<=1080]+bestaudio/best"
        elif quality == '720':
            fmt = "bv*[height<=720]+ba/bestvideo[height<=720]+bestaudio/best"
        elif quality == '480':
            fmt = "bv*[height<=480]+ba/bestvideo[height<=480]+bestaudio/best"
        elif quality == '360':
            fmt = "bv*[height<=360]+ba/bestvideo[height<=360]+bestaudio/best"
        else: # Best available
            fmt = "bv*+ba/b"
            
        opts['format'] = fmt
        opts['merge_output_format'] = 'mp4'
        
        # Explicitly add VideoRemuxer just in case
        postprocessors.append({
            'key': 'FFmpegVideoRemuxer',
            'preferedformat': 'mp4',
        })
    
    if embed_thumbnail:
        postprocessors.append({'key': 'EmbedThumbnail'})
    
    if write_metadata:
        opts['addmetadata'] = True
        postprocessors.append({'key': 'FFmpegMetadata'})

    # Add accumulated postprocessors
    # Merge with existing ones if any (EmbedThumbnail and FFmpegMetadata might conflict or order matters)
    # Order: ExtractAudio -> EmbedThumbnail -> Metadata -> Remuxer?
    # Actually EmbedThumbnail should happen after conversion?
    # yt-dlp handles PP order usually.
    if 'postprocessors' in opts:
        opts['postprocessors'].extend(postprocessors)
    else:
        opts['postprocessors'] = postprocessors

    return opts

def download_with_hooks(url, opts, progress_hooks=None):
    """
    Executes the download using yt_dlp Python API with progress hooks.
    Re-raises exceptions so the caller can handle errors properly.
    """
    if progress_hooks:
        opts['progress_hooks'] = progress_hooks

    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])

def process_playlist(url, opts):
    """
    Fetches playlist info and returns a list of video entries.
    """
    playlist_opts = opts.copy()
    playlist_opts['noplaylist'] = False
    playlist_opts['extract_flat'] = True # fast extraction

    info = fetch_info(url, playlist_opts)
    if info and 'entries' in info:
        return info['title'], list(info['entries'])
    return None, None

def perform_dry_run(url, format_type='video', quality='1080', audio_format='mp3', cookies_path=None, browser=None, output_dir='.', playlist_items=None, 
                    download_archive=None, subs_enabled=False, subs_type=None, subs_langs=None, subs_format=None, subs_embed=False,
                    write_info_json=True, write_thumbnail=True, embed_thumbnail=False, write_metadata=True, split_chapters=False):
    """
    Simulates the download process and prints the plan.
    """
    print("\n--- DRY RUN PLAN ---")
    print(f"URL: {url}")
    print(f"Output Directory: {output_dir}")
    print(f"Mode: {format_type.upper()}")
    
    opts = build_ydl_opts(
        format_type=format_type,
        quality=quality,
        audio_format=audio_format,
        cookies_path=cookies_path,
        browser=browser,
        output_dir=output_dir,
        playlist_items=playlist_items,
        download_archive=download_archive,
        subs_enabled=subs_enabled,
        subs_type=subs_type,
        subs_langs=subs_langs,
        subs_format=subs_format,
        subs_embed=subs_embed,
        write_info_json=write_info_json,
        write_thumbnail=write_thumbnail,
        embed_thumbnail=embed_thumbnail,
        write_metadata=write_metadata,
        split_chapters=split_chapters
    )
    
    # Force some settings for dry run
    opts['simulate'] = True
    opts['quiet'] = True
    opts['extract_flat'] = True
    
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            print("Simulating item discovery...")
            info = ydl.extract_info(url, download=False)
            
            if not info:
                print("Error: Could not fetch information.")
                return

            entries = []
            if 'entries' in info:
                entries = list(info['entries'])
                print(f"Playlist/Channel: {info.get('title')}")
                print(f"Total entries found: {len(entries)}")
            else:
                entries = [info]
                print(f"Single Video: {info.get('title')}")

            print("\nPreview of items to be processed:")
            for i, entry in enumerate(entries[:5], 1):
                title = entry.get('title', 'Unknown')
                filename = ydl.prepare_filename(entry)
                print(f"  {i}. {title}")
                print(f"     -> {filename}")
                
            if len(entries) > 5:
                print(f"  ... and {len(entries) - 5} more.")
                
    except Exception as e:
        print(f"Dry run error: {e}")
    print("--- END DRY RUN ---\n")
