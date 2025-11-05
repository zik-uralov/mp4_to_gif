# Video to GIF Converter

Python utility for turning MP4 videos into animated GIFs through a single script.
It offers both a command-line workflow for automation and a Tkinter-based GUI
for manual tweaking of export settings.

## What It Does
- Converts `.mp4` files into `.gif` animations using MoviePy and Pillow.
- Lets you trim clips, resize the output, and limit palette colours to keep file
  sizes manageable.
- Supports multiple MoviePy backends (`imageio`, `ImageMagick`, `ffmpeg`) and
  maps palette optimisation flags for each of them.
- Includes a GUI that keeps the application responsive by running the heavy
  conversion work in a background thread.

## Requirements
- Python 3.10 or newer.
- [MoviePy](https://zulko.github.io/moviepy/), [Pillow](https://python-pillow.org/),
  and their runtime dependencies (e.g. `imageio`).
- Optional:
  - ImageMagick or FFmpeg if you intend to use those MoviePy backends.
  - Tkinter (usually bundled with Python on Windows and macOS) for the GUI mode.

Install dependencies into your environment:

```bash
pip install -r requirements.txt  # or pip install moviepy pillow imageio
```

## Command-Line Usage
Invoke the script by passing an input MP4 and the desired GIF name. Omitted paths
default to `000.mp4` and `output_animation.gif` respectively.

```bash
python mp4_to_gif.py my_clip.mp4 my_clip.gif \
  --fps 12 \
  --max-width 480 \
  --start 2 \
  --duration 6 \
  --colors 128 \
  --program imageio \
  --opt nq
```

### Helpful Flags
- `--fps`: lower values reduce file size; 10–15 FPS often balances smoothness
  and weight.
- `--max-width`: shrink large clips while preserving the aspect ratio.
- `--start` / `--duration`: trim the segment of the video to export.
- `--colors`: bound the palette between 2 and 256 colours for smaller GIFs.
- `--program`: choose the MoviePy backend (`imageio` by default).
- `--opt`: palette optimisation algorithm when using the `imageio` backend.
- `--fuzz`: ImageMagick-only colour merging threshold (percentage).

## GUI Usage
Launch the graphical interface instead of the CLI workflow:

```bash
python mp4_to_gif.py --gui
```

Select the MP4 file, tweak the parameters, and click **Convert**. The GUI keeps
the window responsive by running the MoviePy conversion in a background thread.
Status updates appear at the bottom of the window when the conversion completes.

## Project Structure
- `mp4_to_gif.py`: main script containing the conversion logic, CLI entry point,
  and Tkinter GUI.
- `000.mp4`: sample input video (replace with your own footage).
- `output_animation.gif`: example output GIF.

## Tips
- Stick to short clips or reduced frame rates to keep GIFs lightweight.
- Experiment with both `nq` and `wu` optimisers; one may produce better colour
  gradients depending on the source.
- If you see backend errors, confirm the required tools (ImageMagick or FFmpeg)
  are installed and visible on your system `PATH`.

