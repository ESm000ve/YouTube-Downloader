import sys
import os

try:
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn, TransferSpeedColumn, DownloadColumn
    from rich.prompt import Prompt, IntPrompt, Confirm
    from rich import print as rprint
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    print("Rich is not installed. Falling back to basic UI.")
    print("Install rich for better experience: pip install rich")

class UI:
    def __init__(self):
        if RICH_AVAILABLE:
            self.console = Console()
        else:
            self.console = None

    def print_title(self, text):
        if RICH_AVAILABLE:
            self.console.print(f"\n[bold cyan]=== {text} ===[/bold cyan]")
        else:
            print(f"\n=== {text} ===")

    def print_error(self, text):
        if RICH_AVAILABLE:
            self.console.print(f"[bold red]Error:[/bold red] {text}")
        else:
            print(f"Error: {text}")

    def print_success(self, text):
        if RICH_AVAILABLE:
            self.console.print(f"[bold green]Success:[/bold green] {text}")
        else:
            print(f"Success: {text}")
            
    def print_info(self, text):
        if RICH_AVAILABLE:
            self.console.print(f"[blue]{text}[/blue]")
        else:
            print(text)

    def ask_choice(self, prompt, choices, default=None):
        if not RICH_AVAILABLE:
            print(prompt)
            for i, c in enumerate(choices, 1):
                print(f"{i}. {c}")
            while True:
                try:
                    val = input(f"Enter choice ({1}-{len(choices)}) [{default}]: ").strip()
                    if not val and default:
                        return default
                    val = int(val)
                    if 1 <= val <= len(choices):
                        return val
                except ValueError:
                    pass
        else:
            # Rich prompt
            self.console.print(prompt)
            for i, c in enumerate(choices, 1):
                self.console.print(f"[green]{i}.[/green] {c}")
            
            return IntPrompt.ask("Enter choice", choices=[str(i) for i in range(1, len(choices)+1)], default=default)

    def ask_input(self, prompt, default=None):
        if RICH_AVAILABLE:
            return Prompt.ask(prompt, default=default)
        else:
            d_str = f" [{default}]" if default else ""
            return input(f"{prompt}{d_str}: ").strip() or default

    def ask_confirm(self, prompt, default=True):
        if RICH_AVAILABLE:
            return Confirm.ask(prompt, default=default)
        else:
            d_str = " [Y/n]" if default else " [y/N]"
            res = input(f"{prompt}{d_str}: ").strip().lower()
            if not res: return default
            return res == 'y'

    def render_playlist_table(self, entries):
        if not RICH_AVAILABLE:
            for i, entry in enumerate(entries, 1):
                print(f"{i}. {entry.get('title', 'Unknown')}")
            return

        table = Table(title="Playlist Videos")
        table.add_column("#", justify="right", style="cyan", no_wrap=True)
        table.add_column("Title", style="magenta")
        table.add_column("ID", style="green")
        
        # Limit to 50 for performance/screen space if huge
        limit = 50
        for i, entry in enumerate(entries[:limit], 1):
            table.add_row(str(i), entry.get('title', 'Unknown'), entry.get('id', 'Unknown'))
            
        if len(entries) > limit:
            table.add_row("...", f"And {len(entries)-limit} more items...", "")
            
        self.console.print(table)

    def render_formats_preview(self, formats_list):
        if not formats_list:
            self.print_info("No formats found.")
            return

        # Group by resolution
        res_map = {}
        audio_only = []
        
        for f in formats_list:
            height = f.get('height')
            ext = f.get('ext')
            classification = f.get('classification', 'combined')
            
            if classification == 'audio-only':
                audio_only.append(f"{ext}")
                continue
                
            if height:
                if height not in res_map:
                    res_map[height] = []
                res_map[height].append(f"{ext} ({classification})")

        # Build Output
        output = []
        
        # Sort resolutions desc
        sorted_heights = sorted(res_map.keys(), reverse=True)
        for h in sorted_heights:
            unique_opts = sorted(list(set(res_map[h]))) # dedup
            output.append(f"- {h}p: {', '.join(unique_opts)}")
            
        if audio_only:
            output.append(f"- Audio Only: {len(audio_only)} variants ({', '.join(sorted(list(set(audio_only))))})")
            
        summary_text = "\n".join(output)

        if RICH_AVAILABLE:
            from rich.panel import Panel
            self.console.print(Panel(summary_text, title="Available Formats", border_style="blue"))
        else:
            print("Available Formats:")
            print(summary_text)

    def render_selection_summary(self, total, selected_count, criteria, selection_range=None):
        if not RICH_AVAILABLE:
            print(f"Selection Summary: {selected_count}/{total} items (Criteria: {criteria})")
            return

        from rich.panel import Panel
        from rich.text import Text
        
        text = Text()
        text.append(f"Total Items: {total}\n", style="dim")
        text.append(f"Selected:    {selected_count} ", style="bold green")
        text.append(f"({(selected_count/total)*100:.1f}%)\n")
        text.append(f"Criteria:    {criteria}\n", style="cyan")
        if selection_range:
             text.append(f"Range:       {selection_range}", style="yellow")
             
        self.console.print(Panel(text, title="Selection Summary", style="green", border_style="green"))

    def create_progress(self):
        if RICH_AVAILABLE:
            return Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
                console=self.console
            )
        return None

# Global UI instance
ui = UI()
