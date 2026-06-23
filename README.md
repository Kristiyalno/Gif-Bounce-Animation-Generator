# GIF Ping-Pong Utility

A small desktop app that takes any GIF and produces a ping-pong version: the animation plays forward, then backward in a seamless loop, with no duplicate frames at the turnaround points.

Given a GIF with frames `[A, B, C, D]`, the output plays `[A, B, C, D, C, B, A, B, C, D, ...]` indefinitely.

## Requirements

- Python 3.10+
- [Pillow](https://python-pillow.org/) (`pip install Pillow`)
- Tkinter (included with most standard Python installations on Windows and macOS; on Linux, install `python3-tk` via your package manager)

## Usage

```
python gif_bounce.py
```

Click **Select GIFs**, pick one or more files, and let it run. No save dialog. Outputs land automatically in a `results/` folder created next to the script.

Output filenames match the source filename exactly (`<original_name>.gif`). If a file with that name already exists in `results/`, a counter is appended (`<original_name>_1.gif`, `<original_name>_2.gif`, etc.) so nothing gets overwritten.

## Batch processing

Multiple files can be selected in the file dialog at once. They are processed in parallel using a thread pool (4 workers by default), so a large batch finishes significantly faster than sequential processing would.

## Console

The window includes a dark log panel that shows what is happening in real time:

| Prefix | Meaning |
|--------|---------|
| `[START]` | File picked up by a worker |
| `[FRAMES]` | Frame count read from the source GIF |
| `[SAVE]` | Writing the output file |
| `[DONE]` | File finished successfully |
| `[ERROR]` | Something went wrong, with the reason |

Each line is timestamped. The remaining file count is shown next to the button and updates as each file completes.

## Notes on GIF handling

Standard Pillow tutorials extract GIF frames by reading each frame directly via `ImageSequence.Iterator`. This produces wrong results for optimized GIFs, where each frame only encodes the pixels that changed relative to the previous one (delta encoding). This tool uses `im.seek()` instead, which lets Pillow handle compositing and disposal internally, then snapshots each result as RGBA. The output is visually correct regardless of how the source GIF was encoded.

Per-frame durations are also preserved. Many GIFs use variable timing (e.g. a long pause on the first frame), and a naive implementation reads a single global duration value and applies it uniformly. This version reads each frame's duration individually and maps them correctly onto the ping-pong sequence, including the reversed half.

## License

Do whatever you want with it.