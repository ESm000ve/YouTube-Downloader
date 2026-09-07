from flask import Flask, render_template, request, jsonify, Response, stream_with_context
import threading
import time
import json
import os
import queue

# Import existing modules
import config
from downloader import fetch_info, build_ydl_opts, download_with_hooks, get_available_formats, QuietLogger

app = Flask(__name__)

# Global state for progress tracking
# Format: { 'task_id': { 'status': 'downloading', 'filename': '...', 'percent': 0, 'speed': '...', 'eta': '...', 'total': ... } }
progress_data = {}
progress_queues = {} # Map task_id to a queue for SSE
cancel_events = {}  # Map task_id to threading.Event for cancellation

def generate_task_id():
    return str(int(time.time() * 1000))

def cleanup_old_tasks():
    current_time = time.time()
    to_delete = []
    for tid in list(progress_data.keys()):
        # Task ID is timestamp in ms. Delete if older than 12 hours (43200 seconds)
        try:
            task_time = float(tid) / 1000
            if current_time - task_time > 43200:
                to_delete.append(tid)
        except ValueError:
            pass
            
    for tid in to_delete:
        progress_data.pop(tid, None)
        cancel_events.pop(tid, None)
        progress_queues.pop(tid, None)

# Helper for Download History
def get_history_file():
    return os.path.join(config.CONFIG_DIR, 'history.json')

def load_history():
    hf = get_history_file()
    if os.path.exists(hf):
        try:
             with open(hf, 'r') as f:
                 return json.load(f)
        except: pass
    return []

def save_history(hist):
    try:
        with open(get_history_file(), 'w') as f:
            json.dump(hist, f, indent=4)
    except Exception as e:
         print(f"Warn: could not save history: {e}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/config', methods=['GET', 'POST'])
def handle_config():
    if request.method == 'GET':
        return jsonify(config.load_config())
    else:
        new_config = request.json
        config.save_config(new_config)
        return jsonify({"status": "success", "config": new_config})

@app.route('/api/history', methods=['GET', 'DELETE'])
def handle_history():
    if request.method == 'GET':
        return jsonify(load_history())
    else:
        save_history([])
        return jsonify({"status": "cleared"})

@app.route('/api/info', methods=['POST'])
def get_info():
    data = request.json
    url = data.get('url')
    auth_config = data.get('auth', {})

    # Construct opts for info fetching.
    # NOTE: Do NOT force 'web'/'mweb' player_client here — those require browser
    # cookies + a JS runtime. Without them yt-dlp only gets storyboard images
    # and raises "Requested format is not available". Let yt-dlp pick clients
    # automatically (it uses tv_embedded + others that work without auth).
    opts = {
        'extract_flat': True,
        'quiet': True,
        'no_warnings': True,
        'logger': QuietLogger(),
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-us,en;q=0.5',
            'Sec-Fetch-Mode': 'navigate',
        },
    }

    # Handle Auth
    if auth_config.get('method') == 'cookies_txt':
        opts['cookiefile'] = auth_config.get('cookies_path')
    elif auth_config.get('method') == 'browser':
        opts['cookiesfrombrowser'] = (auth_config.get('browser', 'chrome'),)

    info = fetch_info(url, opts)
    
    if not info:
        return jsonify({"error": "Could not fetch information"}), 400
        
    # Get available formats if it's a single video
    formats = []
    if 'entries' not in info:
        cfb = opts.get('cookiesfrombrowser')
        browser_name = cfb[0] if cfb else None
        formats = get_available_formats(url, opts.get('cookiefile'), browser_name)
        
    return jsonify({
        "info": info,
        "formats": formats
    })

@app.route('/api/summarize', methods=['POST'])
def summarize_playlist():
    data = request.json
    titles = data.get('titles', [])
    if not titles:
        return jsonify({"error": "No titles provided"}), 400
        
    try:
        gemini_api_key = config.load_config().get('gemini_api_key', '')
        if not gemini_api_key:
            return jsonify({"error": "Gemini API Key is not configured in Settings"}), 200
            
        from google import genai
        client = genai.Client(api_key=gemini_api_key)
        
        prompt = f"Summarize the overarching topics of the following {len(titles)} videos in 3-4 concise sentences. Do not list them individually, just give a high-level overview of what this playlist is about:\n\n"
        prompt += "\n".join([f"- {t}" for t in titles[:100]])
        
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt
        )
        return jsonify({"summary": response.text})
    except Exception as e:
        return jsonify({"error": f"Failed to generate summary: {str(e)}"}), 200

@app.route('/api/describe', methods=['POST'])
def describe_video():
    """AI-powered one-liner description for a single video based on title + channel."""
    data = request.json
    title = data.get('title', '')
    channel = data.get('channel', '')
    
    if not title:
        return jsonify({"error": "No title provided"}), 400
    
    try:
        gemini_api_key = config.load_config().get('gemini_api_key', '')
        if not gemini_api_key:
            return jsonify({"error": "Gemini API Key is not configured in Settings"}), 200
            
        from google import genai
        client = genai.Client(api_key=gemini_api_key)
        
        prompt = f'Based on this YouTube video title and channel, write a single concise sentence (max 20 words) describing what the viewer will learn or see. Be specific, not generic. No quotes.\n\nTitle: "{title}"\nChannel: "{channel}"'
        
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt
        )
        return jsonify({"description": response.text.strip()})
    except Exception as e:
        return jsonify({"error": str(e)}), 200 # Return 200 to allow silent frontend error handling

@app.route('/api/smart-rename', methods=['POST'])
def smart_rename():
    """AI-powered file renaming to clean up messy YouTube titles."""
    data = request.json
    title = data.get('title', '')
    channel = data.get('channel', '')
    
    if not title:
        return jsonify({"error": "No title provided"}), 400
        
    try:
        gemini_api_key = config.load_config().get('gemini_api_key', '')
        if not gemini_api_key:
            return jsonify({"error": "Gemini API Key is not configured"}), 200
            
        from google import genai
        client = genai.Client(api_key=gemini_api_key)
        
        prompt = f'Clean this YouTube title to be a neat filename. Remove "[OFFICIAL VIDEO]", "(Lyrics)", "4K", "HD", etc. If it is music, use "Artist - Song". Do not include an extension. Return ONLY the clean text.\n\nTitle: "{title}"\nChannel: "{channel}"'
        
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        return jsonify({"clean_name": response.text.strip()})
    except Exception as e:
        return jsonify({"error": str(e)}), 200

@app.route('/api/article', methods=['POST'])
def generate_article():
    """Fetches a video transcript and turns it into a Markdown article."""
    data = request.json
    url = data.get('url')
    
    if not url: return jsonify({"error": "No URL provided"}), 400
    
    import yt_dlp
    opts = {
        'skip_download': True,
        'writesubtitles': True,
        'writeautomaticsub': True,
        'subtitleslangs': ['en'],
        'subtitlesformat': 'vtt',
        'quiet': True,
        'outtmpl': 'temp_subs/%(id)s.%(ext)s' 
    }
    
    try:
        gemini_api_key = config.load_config().get('gemini_api_key', '')
        if not gemini_api_key:
            return jsonify({"error": "Gemini API Key is not configured."}), 200
            
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            video_id = info.get('id')
            vtt_file = f"temp_subs/{video_id}.en.vtt"
            
            if not os.path.exists(vtt_file):
                return jsonify({"error": "No English transcript found for this video."}), 200
                
            with open(vtt_file, 'r', encoding='utf-8') as f:
                transcript = f.read()
            os.remove(vtt_file)
            
        from google import genai
        client = genai.Client(api_key=gemini_api_key)
        prompt = "Turn this video transcript into a well-structured, engaging markdown article or study guide. Use headers, bullet points, and clean formatting. Ignore timestamps.\n\n" + transcript[:50000]
        
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        return jsonify({"article": response.text})
    except Exception as e:
        return jsonify({"error": str(e)}), 200

@app.route('/api/open-directory', methods=['POST'])
def open_directory():
    data = request.json
    path = data.get('path')
    if not path or not os.path.exists(path):
        return jsonify({"error": "Invalid path"}), 400
    
    import subprocess
    try:
        # On macOS, 'open' will open the folder in Finder
        subprocess.run(['open', path], check=True)
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/pick-directory', methods=['POST'])
def pick_directory():
    import subprocess
    try:
        # Use macOS native 'choose folder' dialog via AppleScript
        script = 'tell application "System Events" to activate\nset theFolder to choose folder with prompt "Select Download Destination"\nPOSIX path of theFolder'
        
        result = subprocess.check_output(['osascript', '-e', script], stderr=subprocess.PIPE)
        path = result.decode('utf-8').strip()
        
        if path:
            return jsonify({'path': path})
        else:
            return jsonify({'path': ''}), 400
            
    except subprocess.CalledProcessError:
        # User pressed Cancel
        return jsonify({'path': ''})
    except Exception as e:
        print(f"Error picking directory: {e}")
        return jsonify({'error': str(e)}), 500

def download_thread(task_id, url, title, options, base_output_dir='.'):
    """
    Background thread to run the download
    """
    download_start_time = time.time()
    def progress_hook(d):
        # Check if cancel was requested
        cancel_ev = cancel_events.get(task_id)
        if cancel_ev and cancel_ev.is_set():
            raise Exception('Download cancelled by user')
        
        status = d.get('status')
        
        # Determine if it's a playlist item (check d and d['info_dict'] for robustness)
        info_dict = d.get('info_dict', {})
        item_index = d.get('playlist_index') or info_dict.get('playlist_index') or d.get('item_index')
        total_items = d.get('n_entries') or d.get('playlist_count') or info_dict.get('n_entries')
        
        filename = os.path.basename(d.get('filename', 'unknown'))
        
        data = {
            'status': status,
            'filename': filename,
            'task_id': task_id,
            'playlist_index': item_index,
            'playlist_total': total_items
        }
        
        if status == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
            downloaded = d.get('downloaded_bytes', 0)
            percent = 0
            if total > 0:
                percent = (downloaded / total) * 100
            
            data.update({
                'percent': percent,
                'speed': d.get('speed', 0),
                'eta': d.get('eta', 0),
                'total_bytes': total,
                'downloaded_bytes': downloaded
            })
            
        elif status == 'finished':
             # Finished ONE file, not necessarily the whole task
             data['percent'] = 100
             data['status'] = 'finished_file' # Custom status for frontend to know a file is done
        
        elif status == 'processing':
             # FFmpeg is working
             data['percent'] = 99
             data['status'] = 'processing'
             data['status_text'] = 'Processing with FFmpeg...'

        # Update global state
        if task_id in progress_data:
            current_state = progress_data[task_id].copy()
            if current_state.get('is_playlist') and item_index:
                idx_str = str(item_index)
                if 'queue' in current_state and idx_str in current_state['queue']:
                    # Use normalized status for queue tracking
                    norm_status = data.get('status')
                    if norm_status == 'downloading':
                        current_state['queue'][idx_str]['status'] = 'downloading'
                    elif norm_status in ('finished_file', 'processing', 'finished'):
                        current_state['queue'][idx_str]['status'] = 'completed'
                    elif norm_status == 'error':
                        current_state['queue'][idx_str]['status'] = 'error'
                    
                    # Backfill previous items as completed
                    for i in range(1, int(item_index)):
                        s_i = str(i)
                        if s_i in current_state['queue'] and current_state['queue'][s_i]['status'] == 'pending':
                            current_state['queue'][s_i]['status'] = 'completed'
            
            current_state.update(data)
            progress_data[task_id] = current_state
        else:
            progress_data[task_id] = data
        
        # Push to queue for SSE
        if task_id in progress_queues:
            # We must send a copy or a newly constructed dict to avoid race conditions with SSE thread
            progress_queues[task_id].put(dict(progress_data[task_id]))

    try:
        # Initial check for cancellation
        if cancel_events.get(task_id) and cancel_events[task_id].is_set():
            raise Exception('Download cancelled by user')

        download_with_hooks(url, options, [progress_hook])
    except Exception as e:
        # Check if this was a user-triggered cancellation
        cancel_ev = cancel_events.get(task_id)
        was_cancelled = cancel_ev and cancel_ev.is_set()
        
        if task_id in progress_data:
            current_state = progress_data[task_id].copy()
            final_status = 'cancelled' if was_cancelled else 'error'
            current_state['status'] = final_status
            current_state['error'] = 'Download cancelled' if was_cancelled else str(e)
            
            # If playlist, mark all non-completed items as cancelled/error
            if current_state.get('is_playlist') and 'queue' in current_state:
                for idx_str in current_state['queue']:
                    if current_state['queue'][idx_str]['status'] in ('pending', 'downloading'):
                        current_state['queue'][idx_str]['status'] = final_status
            
            progress_data[task_id] = current_state
            
            if task_id in progress_queues:
                progress_queues[task_id].put(dict(current_state))
             
        # Verification failed or exception occurred
        hist = load_history()
        hist.insert(0, {
            'task_id': task_id,
            'title': title,
            'url': url,
            'date': int(time.time()),
            'status': 'Failed'
        })
        save_history(hist[:50])
        # Cleanup cancel event
        cancel_events.pop(task_id, None)
        return

    # Post-Download Verification: Check if any NEW media files were created during this download
    files_found = False
    try:
        if base_output_dir and os.path.exists(base_output_dir):
            for root, dirs, files in os.walk(base_output_dir):
                for f in files:
                    f_lower = f.lower()
                    if any(f_lower.endswith(ext) for ext in ('.mp4', '.mkv', '.mp3', '.m4a', '.wav', '.webm')):
                        f_path = os.path.join(root, f)
                        # Only count files created/modified AFTER download started
                        if os.path.getsize(f_path) > 0 and os.path.getmtime(f_path) >= download_start_time:
                            files_found = True
                            break
                if files_found: break
    except: pass

    if not files_found:
        if task_id in progress_queues:
            progress_queues[task_id].put({
                'status': 'error', 
                'error': 'No media files were downloaded. Please check if FFmpeg is installed and the URL is correct.'
            })
        status_for_history = 'Failed (No Files)'
    else:
        # Signal completion with output directory
        if task_id in progress_queues:
            progress_queues[task_id].put({
                'status': 'completed', 
                'percent': 100,
                'output_dir': base_output_dir
            })
        status_for_history = 'Completed'

    hist = load_history()
    hist.insert(0, {
        'task_id': task_id,
        'title': title,
        'url': url,
        'date': int(time.time()),
        'status': status_for_history
    })
    save_history(hist[:50])
    # Cleanup cancel event
    cancel_events.pop(task_id, None)

@app.route('/api/download', methods=['POST'])
def start_download():
    cleanup_old_tasks()
    data = request.json
    url = data.get('url')
    title = data.get('title', 'Unknown Title')
    options_data = data.get('options', {})
    
    task_id = generate_task_id()
    
    # Construct ydl options from request
    # We need to map frontend options to build_ydl_opts arguments
    
    # Extract arguments
    format_type = options_data.get('format_type', 'video')
    quality = options_data.get('quality', '1080')
    audio_format = options_data.get('audio_format', 'mp3')
    
    # Auth — only use cookies if explicitly requested by the UI
    auth = options_data.get('auth', {})
    cookies_path = None
    browser = None
    if auth.get('method') == 'cookies_txt':
        cookies_path = auth.get('cookies_path')
    elif auth.get('method') == 'browser':
        browser = auth.get('browser', 'chrome')
        
    output_dir = options_data.get('output_dir', '').strip()
    if not output_dir or output_dir == '.':
        # Fall back to config default, then ~/Downloads
        cfg = config.load_config()
        output_dir = cfg.get('output_dir', '').strip()
        if not output_dir or output_dir == '.':
            output_dir = os.path.expanduser('~/Downloads')
    
    # Subtitles
    subs = options_data.get('subtitles', {})
    
    # Advanced
    adv = options_data.get('advanced', {})

    opts = build_ydl_opts(
        format_type=format_type,
        quality=quality,
        audio_format=audio_format,
        cookies_path=cookies_path,
        browser=browser,
        output_dir=output_dir,
        # Playlist items handled by URL or selection? 
        # For now, let's assume URL is specific or we download all.
        # If we need selection, we pass 'playlist_items' string.
        playlist_items=options_data.get('playlist_items'),
        
        subs_enabled=subs.get('enabled', False),
        subs_type=subs.get('type'),
        subs_langs=subs.get('langs'),
        subs_format=subs.get('format'),
        subs_embed=subs.get('embed', False),
        
        write_info_json=adv.get('write_info_json', False),
        write_thumbnail=adv.get('write_thumbnail', False),
        embed_thumbnail=adv.get('embed_thumbnail', False),
        write_metadata=adv.get('write_metadata', True),
        split_chapters=adv.get('split_chapters', False),
        use_playlist_subfolder=adv.get('use_playlist_subfolder', False),
        download_transcript=adv.get('download_transcript', False),
        is_single_video=options_data.get('is_single_video', False),
        custom_filename=options_data.get('custom_filename')
    )
    
    # Initialize queue and cancel event for this task
    progress_queues[task_id] = queue.Queue()
    cancel_events[task_id] = threading.Event()
    
    # Initialize progress_data for playlist queue tracking
    playlist_entries = data.get('playlist_entries', []) 
    if playlist_entries:
        progress_data[task_id] = {
            'task_id': task_id,
            'status': 'starting',
            'is_playlist': True,
            'queue': { 
                str(item['index']): { 
                    'title': item['title'], 
                    'thumbnail': item.get('thumbnail', ''),
                    'duration': item.get('duration', ''),
                    'status': 'pending' 
                } for item in playlist_entries 
            }
        }
    
    # Start thread
    t = threading.Thread(target=download_thread, args=(task_id, url, title, opts, output_dir))
    t.start()
    
    return jsonify({"status": "started", "task_id": task_id})

@app.route('/api/cancel/<task_id>', methods=['POST'])
def cancel_download(task_id):
    """Signal a running download to stop at the next progress hook tick."""
    ev = cancel_events.get(task_id)
    if ev:
        ev.set()
        return jsonify({"status": "cancelling"})
    return jsonify({"error": "Task not found"}), 404

@app.route('/api/progress/<task_id>')
def stream_progress(task_id):
    def generate():
        q = progress_queues.get(task_id)
        if not q:
            return
            
        while True:
            try:
                data = q.get(timeout=30) # Wait for update
                yield f"data: {json.dumps(data)}\n\n"
                if data.get('status') in ['completed', 'error', 'cancelled']:
                    break
            except queue.Empty:
                # Send keepalive
                yield f"data: {json.dumps({'status': 'keepalive'})}\n\n"
            except Exception:
                break
                
        # Cleanup
        if task_id in progress_queues:
            del progress_queues[task_id]
            
    return Response(stream_with_context(generate()), mimetype='text/event-stream')

if __name__ == '__main__':
    # Ensure templates and static exist
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    # Open browser
    import webbrowser
    def open_browser():
        webbrowser.open_new('http://127.0.0.1:5001/')
        
    threading.Timer(1, open_browser).start()
    
    app.run(debug=True, port=5001)
