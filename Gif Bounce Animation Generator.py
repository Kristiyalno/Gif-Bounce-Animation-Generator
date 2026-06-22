import tkinter as tk
from tkinter import filedialog
from PIL import Image
import threading
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime


RESULTS_DIR_NAME = "results"


def get_results_dir() -> Path:
    script_dir = Path(__file__).resolve().parent
    results_dir = script_dir / RESULTS_DIR_NAME
    results_dir.mkdir(exist_ok=True)
    return results_dir


def extract_frames(im: Image.Image) -> tuple[list[Image.Image], list[int]]:
    frames: list[Image.Image] = []
    durations: list[int] = []
    for i in range(im.n_frames):
        im.seek(i)
        duration = im.info.get("duration", 100)
        durations.append(int(duration))
        frames.append(im.convert("RGBA"))
    return frames, durations


def make_ping_pong(
    frames: list[Image.Image],
    durations: list[int],
) -> tuple[list[Image.Image], list[int]]:
    reversed_frames = frames[-2:0:-1]
    reversed_durations = durations[-2:0:-1]
    return frames + reversed_frames, durations + reversed_durations


def process_gif(input_path: str, log: callable) -> tuple[bool, str, str]:
    """
    Process a single GIF. Returns (success, input_path, message).
    log(msg) is called to emit progress lines.
    """
    name = os.path.basename(input_path)
    try:
        log(f"[START]  {name}")

        with Image.open(input_path) as im:
            if not hasattr(im, "n_frames") or im.n_frames < 2:
                raise ValueError("fewer than 2 frames")
            log(f"[FRAMES] {name}  ({im.n_frames} frames)")
            frames, durations = extract_frames(im)

        ping_pong_frames, ping_pong_durations = make_ping_pong(frames, durations)

        stem = Path(input_path).stem
        output_path = get_results_dir() / f"{stem}.gif"

        counter = 1
        while output_path.exists():
            output_path = get_results_dir() / f"{stem}_{counter}.gif"
            counter += 1

        log(f"[SAVE]   {name}  -> {output_path.name}")
        ping_pong_frames[0].save(
            str(output_path),
            save_all=True,
            append_images=ping_pong_frames[1:],
            duration=ping_pong_durations,
            loop=0,
            disposal=2,
        )

        log(f"[DONE]   {name}")
        return True, input_path, str(output_path)

    except Exception as e:
        log(f"[ERROR]  {name}  {e}")
        return False, input_path, str(e)


class App:
    MAX_WORKERS = 4

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("GIF Ping-Pong Utility")
        root.geometry("560x420")
        root.resizable(True, True)
        root.minsize(420, 300)

        # Top bar
        top = tk.Frame(root)
        top.pack(fill=tk.X, padx=12, pady=(12, 4))

        self.button = tk.Button(
            top,
            text="Select GIFs",
            command=self._on_click,
            bg="#4CAF50",
            fg="white",
            font=("Arial", 10, "bold"),
            padx=10,
        )
        self.button.pack(side=tk.LEFT)

        self.status = tk.Label(top, text="", font=("Arial", 9, "italic"), anchor="w")
        self.status.pack(side=tk.LEFT, padx=10)

        # Console
        console_frame = tk.Frame(root)
        console_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=(4, 12))

        self.console = tk.Text(
            console_frame,
            bg="#1e1e1e",
            fg="#d4d4d4",
            font=("Courier", 9),
            state=tk.DISABLED,
            wrap=tk.NONE,
            relief=tk.FLAT,
            borderwidth=0,
        )
        scrollbar_y = tk.Scrollbar(console_frame, command=self.console.yview)
        scrollbar_x = tk.Scrollbar(console_frame, orient=tk.HORIZONTAL, command=self.console.xview)
        self.console.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)

        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.console.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Tag colors for log prefixes
        self.console.tag_configure("start",  foreground="#569cd6")
        self.console.tag_configure("frames", foreground="#9cdcfe")
        self.console.tag_configure("save",   foreground="#ce9178")
        self.console.tag_configure("done",   foreground="#4ec9b0")
        self.console.tag_configure("error",  foreground="#f44747")
        self.console.tag_configure("info",   foreground="#808080")

        self._active = 0
        self._lock = threading.Lock()
        self._log("GIF Ping-Pong Utility ready.", "info")
        results_dir = get_results_dir()
        self._log(f"Output folder: {results_dir}", "info")

    def _log(self, message: str, tag: str = "") -> None:
        """Append a line to the console. Thread-safe via root.after."""
        def _write():
            self.console.config(state=tk.NORMAL)
            ts = datetime.now().strftime("%H:%M:%S")
            line = f"{ts}  {message}\n"
            self.console.insert(tk.END, line, tag)
            self.console.see(tk.END)
            self.console.config(state=tk.DISABLED)
        self.root.after(0, _write)

    def _make_log_fn(self, prefix_to_tag: dict) -> callable:
        """Return a log function that picks a tag based on bracket prefix."""
        def log(msg: str) -> None:
            tag = ""
            for prefix, t in prefix_to_tag.items():
                if msg.startswith(prefix):
                    tag = t
                    break
            self._log(msg, tag)
        return log

    def _on_click(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Select GIFs",
            filetypes=[("GIF files", "*.gif")],
        )
        if not paths:
            return

        self.button.config(state=tk.DISABLED)
        n = len(paths)
        self._log(f"Queued {n} file{'s' if n != 1 else ''}.", "info")
        self._active = n
        self._update_status()

        prefix_map = {
            "[START]":  "start",
            "[FRAMES]": "frames",
            "[SAVE]":   "save",
            "[DONE]":   "done",
            "[ERROR]":  "error",
        }
        log_fn = self._make_log_fn(prefix_map)

        def worker():
            with ThreadPoolExecutor(max_workers=self.MAX_WORKERS) as executor:
                futures = {executor.submit(process_gif, p, log_fn): p for p in paths}
                for future in as_completed(futures):
                    future.result()
                    with self._lock:
                        self._active -= 1
                    self.root.after(0, self._on_one_done)

        threading.Thread(target=worker, daemon=True).start()

    def _update_status(self) -> None:
        if self._active > 0:
            self.status.config(text=f"{self._active} remaining", fg="#569cd6")
        else:
            self.status.config(text="All done.", fg="#4ec9b0")

    def _on_one_done(self) -> None:
        self._update_status()
        if self._active == 0:
            self.button.config(state=tk.NORMAL)
            self._log("All files processed.", "info")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()