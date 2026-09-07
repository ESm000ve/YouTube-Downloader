import sys
import os
from downloader import fetch_info, get_available_formats, build_ydl_opts, download_with_hooks, perform_dry_run
from utils import create_directory, sanitize_filename, parse_index_spec, indices_to_ranges, filter_indices_by_keyword
import config
from ui import ui

def main():
    ui.print_title("YouTube Downloader (yt-dlp + FFmpeg)")
    
    # Load Config
    cfg = config.load_config()
    
    while True:
        # Main Menu
        menu_options = ["Download Content", "Exit"]
        choice = ui.ask_choice("\nMain Menu:", menu_options)
        
        if choice == 2:
            ui.print_info("Exiting...")
            sys.exit(0)
            
        url = ui.ask_input("Enter YouTube URL").strip()
        if not url:
            ui.print_error("URL cannot be empty.")
            continue
            
        # Base Output Directory
        default_dir = cfg.get("output_dir", ".")
        base_dir_input = ui.ask_input(f"Base output directory", default=default_dir).strip()
        base_output_dir = os.path.expanduser(base_dir_input) if base_dir_input else "."
        
        if not os.path.exists(base_output_dir):
            try:
                create_directory(base_output_dir)
            except Exception as e:
                ui.print_error(f"Error creating directory: {e}")
                continue
        elif os.path.isfile(base_output_dir):
            ui.print_error(f"Error: {base_output_dir} is a file, not a directory.")
            continue

        # Update config
        cfg["output_dir"] = base_output_dir

        # Authentication
        auth_opts = ["None", "Use browser cookies", "Use cookies.txt"]
        default_auth = {"none": 1, "browser": 2, "cookies_txt": 3}.get(cfg.get("auth_method", "none"), 1)
        auth_choice = ui.ask_choice("Authentication (Optional):", auth_opts, default=str(default_auth))
        
        cookies_path = None
        browser = None
        
        if auth_choice == 2:
            cfg["auth_method"] = "browser"
            default_browser = cfg.get("browser", "chrome")
            browser_name = ui.ask_input("Enter browser name (chrome, firefox, etc.)", default=default_browser).strip().lower()
            browser = browser_name
            cfg["browser"] = browser_name
        elif auth_choice == 3:
            cfg["auth_method"] = "cookies_txt"
            default_cookie = cfg.get("cookies_path", "")
            path = ui.ask_input("Enter path to cookies.txt", default=default_cookie).strip()
            if os.path.exists(path):
                cookies_path = path
                cfg["cookies_path"] = path
            else:
                ui.print_error("File not found. Proceeding without cookies.")
        else:
             cfg["auth_method"] = "none"

        # Fetch Info
        ui.print_info("Fetching information...")
        info_opts = {'extract_flat': True, 'quiet': True}
        if cookies_path: info_opts['cookiefile'] = cookies_path
        if browser: info_opts['cookiesfrombrowser'] = (browser,)

        info = fetch_info(url, info_opts)
        
        if not info:
            ui.print_error("Could not fetch information. Check URL.")
            continue
            
        title = info.get('title', 'Unknown')
        entries = info.get('entries') 
        
        playlist_items = None
        output_subfolder = base_output_dir
        sample_url_for_formats = url
        
        if entries: # Playlist or Channel
            entries = list(entries)
            ui.print_success(f"Found Playlist/Channel: {title}")
            ui.print_info(f"Item Check: Found {len(entries)} items.")
            
            # Show items
            ui.render_playlist_table(entries)
                
            ui.print_info("Selection Options: all, 1-5, exclude 1, filter 'text', max N")
            selection_input = ui.ask_input("Enter selection", default="all").strip()
            
            if selection_input.lower() == 'all':
                playlist_items = None
            elif selection_input.lower().startswith('exclude '):
                spec = selection_input[8:].strip()
                excluded = parse_index_spec(spec)
                all_indices = set(range(1, len(entries) + 1))
                selected = sorted(list(all_indices - excluded))
                if not selected:
                    ui.print_error("Selection became empty. Aborting.")
                    continue
                ui.render_selection_summary(len(entries), len(selected), f"Exclude: {spec}", indices_to_ranges(selected))
                playlist_items = indices_to_ranges(selected)
            elif selection_input.lower().startswith('filter '):
                keyword = selection_input[7:].strip().strip('"')
                selected = filter_indices_by_keyword(entries, keyword)
                if not selected:
                    ui.print_error(f"No matches for '{keyword}'.")
                    continue
                ui.render_selection_summary(len(entries), len(selected), f"Filter: '{keyword}'", indices_to_ranges(selected))
                playlist_items = indices_to_ranges(selected)
            elif selection_input.lower().startswith('max '):
                try:
                    n_str = selection_input[4:].strip()
                    n = int(n_str)
                    if n < 1: n = 1
                    if n > len(entries): n = len(entries)
                    ui.render_selection_summary(len(entries), n, f"Max: {n}", f"1-{n}")
                    playlist_items = f"1-{n}"
                except ValueError:
                    ui.print_error("Invalid N.")
                    continue
            else:
                if parse_index_spec(selection_input):
                    playlist_items = selection_input.replace(" ", "")
                else:
                    ui.print_error("Invalid selection format.")
                    continue
            
            # Folder Name
            safe_title = sanitize_filename(title)
            output_subfolder = os.path.join(base_output_dir, safe_title)
            create_directory(output_subfolder)
            
            if entries:
                first_entry = entries[0]
                sample_url_for_formats = first_entry.get('url') or first_entry.get('webpage_url') or f"https://www.youtube.com/watch?v={first_entry.get('id')}"

        else: # Single Video
            ui.print_success(f"Found Video: {title}")

        # Formats Preview
        ui.print_info("Analyzing formats...")
        formats_list = get_available_formats(sample_url_for_formats, cookies_path, browser)
        ui.render_formats_preview(formats_list)

        # Format Selection
        format_options = ["Video (MP4)", "Audio Only"]
        format_choice = ui.ask_choice("Select Format:", format_options)
        
        format_type = 'video'
        quality = '1080'
        audio_format = 'mp3'
        
        if format_choice == 1:
            cfg["video_format"] = "mp4" # implied
            quality_options = ["4k", "1080", "720", "480", "360", "Best Available"]
            quality_map = {1: '4k', 2: '1080', 3: '720', 4: '480', 5: '360', 6: 'best'}
            default_q = cfg.get("quality", "1080")
            # map default_q back to index?
            default_idx = next((k for k, v in quality_map.items() if v == default_q), 2)
            
            q_choice = ui.ask_choice("Select Quality:", quality_options, default=str(default_idx))
            quality = quality_map[q_choice]
            cfg["quality"] = quality
        else:
            format_type = 'audio'
            audio_options = ["MP3", "WAV"]
            default_a = 1 if cfg.get("audio_format", "mp3") == "mp3" else 2
            a_choice = ui.ask_choice("Select Audio Format:", audio_options, default=str(default_a))
            audio_format = 'mp3' if a_choice == 1 else 'wav'
            cfg["audio_format"] = audio_format

        # Subtitles (Video Only)
        subs_enabled = False
        subs_type = None
        subs_langs = None
        subs_format = None
        subs_embed = False
        
        if format_type == 'video':
            if ui.ask_confirm("Download subtitles?", default=cfg.get("subs_enabled", False)):
                subs_enabled = True
                cfg["subs_enabled"] = True
                
                # Type
                st_map = {1: 'manual', 2: 'auto', 3: 'both'}
                default_st_val = cfg.get("subs_type", "auto")
                default_st = next((k for k, v in st_map.items() if v == default_st_val), 2)
                
                st_choice = ui.ask_choice("Subtitle type: 1) Manual 2) Auto 3) Both", ["Manual", "Auto", "Both"], default=str(default_st))
                subs_type = st_map[st_choice]
                cfg["subs_type"] = subs_type
                
                # Langs
                subs_langs = ui.ask_input("Subtitle languages", default=cfg.get("subs_langs", "en.*")).strip()
                cfg["subs_langs"] = subs_langs
                
                # Format
                sf_map = {1: 'vtt', 2: 'srt', 3: 'best'}
                sf_choice = ui.ask_choice("Subtitle format: 1) vtt 2) srt 3) best", ["vtt", "srt", "best"], default="1")
                subs_format = sf_map[sf_choice]
                
                if ui.ask_confirm("Embed subtitles?", default=False):
                    subs_embed = True
            else:
                cfg["subs_enabled"] = False

        # Metadata
        ui.print_info("Metadata Options:")
        write_info_json = ui.ask_confirm("Save .info.json?", default=cfg.get("write_info_json", True))
        cfg["write_info_json"] = write_info_json
        
        write_thumbnail = ui.ask_confirm("Write thumbnail?", default=cfg.get("write_thumbnail", True))
        cfg["write_thumbnail"] = write_thumbnail
        
        embed_thumbnail = False
        if ui.ask_confirm("Embed thumbnail?", default=cfg.get("embed_thumbnail", False)):
            embed_thumbnail = True
        cfg["embed_thumbnail"] = embed_thumbnail
            
        write_metadata = ui.ask_confirm("Write media tags?", default=cfg.get("write_metadata", True))
        cfg["write_metadata"] = write_metadata
        
        # Chapters
        split_chapters = False
        if format_type == 'audio':
            if ui.ask_confirm("Split chapters?", default=False):
                split_chapters = True

        # Duplicates/Archive
        download_archive = None
        if ui.ask_confirm("Skip duplicates (archive)?", default=True):
             # Default archive location
            target_dir = output_subfolder if output_subfolder and output_subfolder != "." else "."
            download_archive = os.path.join(target_dir, ".download_archive.txt")
            
            parent_dir = os.path.dirname(os.path.abspath(download_archive))
            if parent_dir and not os.path.exists(parent_dir):
                create_directory(parent_dir)

        # Dry Run
        dry_run = ui.ask_confirm("Dry run (no download)?", default=False)
        
        if dry_run:
            perform_dry_run(
                url=url,
                format_type=format_type,
                quality=quality,
                audio_format=audio_format,
                cookies_path=cookies_path,
                browser=browser,
                output_dir=output_subfolder,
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
        else:
            ui.print_info("Preparing download...")
            
            # Progress Hook for Rich
            progress = ui.create_progress()
            
            def progress_hook(d):
                if not progress: return
                status = d.get('status')
                if status == 'downloading':
                    # Calculate task ID based on filename or info
                    # Simple approach: one task for current file
                    # We might need to store task_id in a closure or global if we want to update same task
                    # Since yt-dlp calls this repeatedly, we need a persistent task handle.
                    # Dictionary d has 'filename' or 'info_dict' with 'title'.
                    pass
            
            # Since hook is stateless, we need a manager class or external state.
            # Simple Hack: Use a list to store task_id [task_id]
            task_handle = [None]
            
            def rich_hook(d):
                if not progress: return
                status = d.get('status')
                filename = d.get('filename', 'Unknown File')
                title = os.path.basename(filename)
                
                if status == 'downloading':
                    total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
                    downloaded = d.get('downloaded_bytes', 0)
                    
                    if task_handle[0] is None:
                         task_handle[0] = progress.add_task(f"Downloading {title}", total=total)
                    
                    progress.update(task_handle[0], completed=downloaded, total=total, description=f"Downloading {title}")
                    
                elif status == 'finished':
                    if task_handle[0] is not None:
                        progress.update(task_handle[0], completed=d.get('total_bytes'), description=f"Finished {title}")
                        # Don't remove, or maybe recreate for next file?
                        # If playlist, we want new task for next file.
                        # Ideally mark as done/invisible or keep listed.
                        # For now, let's keep it. Does yt-dlp provide a clear "done with this file" vs "starting next"?
                        # 'finished' means download finished, processing might start.
                        pass
            
            # We need to handle multiple files in playlist. 'finished' hook is per file.
            # If we reuse task_handle[0], we need to reset it on next start?
            # Or assume if status=='downloading' and task is finished, we make new one?
            # Better: map d['filename'] to task_id.
            tasks_map = {}
            
            def robust_hook(d):
                if not progress: return
                filename = d.get('filename', 'pending')
                
                if d['status'] == 'downloading':
                    if filename not in tasks_map:
                         total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
                         tasks_map[filename] = progress.add_task(f"Downloading {os.path.basename(filename)}", total=total)
                    
                    progress.update(tasks_map[filename], completed=d.get('downloaded_bytes', 0))
                elif d['status'] == 'finished':
                    if filename in tasks_map:
                         progress.update(tasks_map[filename], completed=d.get('total_bytes'), description=f"[green]Done:[/green] {os.path.basename(filename)}")

            opts = build_ydl_opts(
                format_type=format_type,
                quality=quality,
                audio_format=audio_format,
                cookies_path=cookies_path,
                browser=browser,
                output_dir=output_subfolder,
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
            
            if progress:
                with progress:
                    download_with_hooks(url, opts, [robust_hook])
            else:
                download_with_hooks(url, opts)
                
            # Save config after successful run
            config.save_config(cfg)
            
        if not ui.ask_confirm("\nDownload another?", default=True):
             break
    
    ui.print_info("Exiting...")

if __name__ == "__main__":
    main()
