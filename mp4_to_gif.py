"""CLI and GUI helpers for converting MP4 videos into animated GIF files."""

import argparse
import threading
from pathlib import Path

from PIL import Image  # type: ignore
from moviepy.editor import VideoFileClip

if not hasattr(Image, "ANTIALIAS"):
    # Pillow 10+ removed Image.ANTIALIAS; map it for MoviePy 1.0.x compatibility.
    Image.ANTIALIAS = Image.Resampling.LANCZOS  # type: ignore[attr-defined]


def map_opt(program: str, opt: str | None) -> str | None:
    """Translate the palette optimisation flag for the selected backend."""
    if not opt:
        return None

    program_name = program.lower()
    if program_name == "imageio":
        return opt
    if opt == "nq":
        return "optimizeplus"
    if opt == "wu":
        return "OptimizeTransparency"
    return opt


def convert_mp4_to_gif(
    mp4_file: str,
    gif_file: str,
    fps: int = 10,
    *,
    max_width: int | None = 900,
    start_time: float | None = None,
    duration: float | None = None,
    colors: int = 128,
    program: str = "imageio",
    opt: str | None = "nq",
    fuzz: float | None = None,
) -> bool:
    """
    Convert an MP4 file to a GIF and apply compression-friendly tweaks.

    Parameters
    ----------
    mp4_file:
        Path to the input MP4 file.
    gif_file:
        Destination path for the GIF file.
    fps:
        Frames per second to export. Lower values reduce the size.
    max_width:
        Resize the clip to this width (maintaining aspect ratio) when larger.
    start_time:
        Optional start time (seconds) for trimming the clip.
    duration:
        Optional duration (seconds) for the trimmed clip.
    colors:
        Maximum number of colours to keep in the GIF palette (2–256).
    program:
        Backend used by MoviePy (`imageio`, `ImageMagick`, or `ffmpeg`).
    opt:
        Palette optimisation algorithm (`nq` or `wu` for imageio).
    fuzz:
        Colour distance threshold (percentage) used by ImageMagick.
    """
    gif_path = Path(gif_file)
    print(f"Converting {mp4_file} to {gif_path}...")

    video_clip = None
    success = False
    try:
        # Load the user-selected video into MoviePy.
        video_clip = VideoFileClip(mp4_file)

        if start_time is not None or duration is not None:
            start = start_time or 0
            end = None if duration is None else start + duration
            # Only render the requested segment when trimming is enabled.
            video_clip = video_clip.subclip(start, end)

        if max_width and video_clip.w > max_width:
            # Downscale large clips so the resulting GIF remains small.
            video_clip = video_clip.resize(width=max_width)

        bounded_colors = max(2, min(256, colors))
        # Backends expect slightly different optimisation flags.
        opt_value = map_opt(program, opt)

        write_kwargs = {"fps": fps, "program": program, "colors": bounded_colors}
        if opt_value:
            write_kwargs["opt"] = opt_value
        if fuzz is not None and program.lower() == "imagemagick":
            write_kwargs["fuzz"] = fuzz

        # MoviePy performs the heavy lifting; this call blocks until finished.
        video_clip.write_gif(gif_path, **write_kwargs)
        print("Conversion successful!")
        success = True
    except Exception as error:
        print(f"An error occurred: {error}")
    finally:
        if video_clip is not None:
            video_clip.close()

    return success


def run_gui(defaults: argparse.Namespace) -> None:
    """Render a Tkinter-based GUI for configuring conversion options."""
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox
        from tkinter import ttk
    except ImportError as tk_error:  # pragma: no cover - Tkinter unavailable
        print("Tkinter is required for the GUI but is not available.")
        print(tk_error)
        return

    # Main window configuration.
    root = tk.Tk()
    root.title("MP4 to GIF Converter")
    root.resizable(False, False)

    content = ttk.Frame(root, padding=16)
    content.grid(column=0, row=0, sticky="nsew")

    for column_index in range(2):
        content.columnconfigure(column_index, weight=1)

    status_var = tk.StringVar(value="Idle")

    # Tkinter string variables keep the widgets in sync with the CLI defaults.
    mp4_var = tk.StringVar(value=defaults.mp4_file or "")
    gif_var = tk.StringVar(value=defaults.gif_file or "")
    fps_var = tk.StringVar(value=str(defaults.fps))
    max_width_var = tk.StringVar(value=str(defaults.max_width))
    start_var = tk.StringVar(value="" if defaults.start is None else str(defaults.start))
    duration_var = tk.StringVar(value="" if defaults.duration is None else str(defaults.duration))
    colors_var = tk.StringVar(value=str(defaults.colors))
    program_var = tk.StringVar(value=defaults.program)
    opt_var = tk.StringVar(value=defaults.opt or "")
    fuzz_var = tk.StringVar(value="" if defaults.fuzz is None else str(defaults.fuzz))

    def browse_mp4() -> None:
        selected = filedialog.askopenfilename(
            title="Select MP4 file",
            filetypes=[("MP4 files", "*.mp4"), ("All files", "*.*")],
        )
        if selected:
            mp4_var.set(selected)
            if not gif_var.get():
                gif_var.set(str(Path(selected).with_suffix(".gif")))

    def browse_gif() -> None:
        suggestion = gif_var.get() or str(Path(mp4_var.get() or "output").with_suffix(".gif"))
        selected = filedialog.asksaveasfilename(
            title="Save GIF as",
            defaultextension=".gif",
            initialfile=Path(suggestion).name,
            filetypes=[("GIF files", "*.gif"), ("All files", "*.*")],
        )
        if selected:
            gif_var.set(selected)

    def parse_optional_float(raw: str) -> float | None:
        raw = raw.strip()
        if not raw:
            return None
        return float(raw)

    def parse_positive_int(raw: str) -> int:
        value = int(raw)
        if value <= 0:
            raise ValueError
        return value

    def parse_color_count(raw: str) -> int:
        value = int(raw)
        if value < 2 or value > 256:
            raise ValueError
        return value

    def update_option_states(*_args: object) -> None:
        program = program_var.get().lower()
        if program == "imageio":
            opt_box.config(state="readonly")
            if opt_var.get() not in ("nq", "wu"):
                opt_var.set("nq")
        else:
            opt_box.config(state="disabled")
            opt_var.set("")

        if program == "imagemagick":
            fuzz_entry.config(state="normal")
        else:
            fuzz_var.set("")
            fuzz_entry.config(state="disabled")

    def on_conversion_finished(success: bool, message: str) -> None:
        # Restore the UI state after the background thread completes.
        status_var.set("Done" if success else "Failed")
        convert_button.config(state=tk.NORMAL)
        if success:
            messagebox.showinfo("Conversion complete", message)
        else:
            messagebox.showerror("Conversion failed", message)

    def perform_conversion() -> None:
        mp4_path = mp4_var.get().strip()
        if not mp4_path:
            messagebox.showerror("Missing input", "Select an MP4 file to convert.")
            return

        gif_path = gif_var.get().strip()
        if not gif_path:
            gif_path = str(Path(mp4_path).with_suffix(".gif"))
            gif_var.set(gif_path)

        try:
            fps_value = parse_positive_int(fps_var.get())
            max_width_value = parse_positive_int(max_width_var.get())
            colors_value = parse_color_count(colors_var.get())
            start_value = parse_optional_float(start_var.get())
            duration_value = parse_optional_float(duration_var.get())
            fuzz_value = parse_optional_float(fuzz_var.get())
        except ValueError:
            messagebox.showerror(
                "Invalid value",
                "Check that FPS, width, colours, and timing fields contain valid numbers.",
            )
            return

        program_value = program_var.get()
        opt_value = opt_var.get().strip() or None

        status_var.set("Converting...")
        convert_button.config(state=tk.DISABLED)

        def task() -> None:
            try:
                # Execute the conversion using the same utility as the CLI path.
                convert_mp4_to_gif(
                    mp4_path,
                    gif_path,
                    fps=fps_value,
                    max_width=max_width_value,
                    start_time=start_value,
                    duration=duration_value,
                    colors=colors_value,
                    program=program_value,
                    opt=opt_value,
                    fuzz=fuzz_value,
                )
            except Exception as exc:  # pragma: no cover - GUI callback
                root.after(0, on_conversion_finished, False, str(exc))
            else:
                root.after(0, on_conversion_finished, True, f"Saved GIF to {gif_path}")

        # Run MoviePy in a worker thread so the GUI stays responsive.
        threading.Thread(target=task, daemon=True).start()

    path_rows = [
        ("MP4 file", mp4_var, browse_mp4),
        ("GIF file", gif_var, browse_gif),
    ]

    for index, (label, var, callback) in enumerate(path_rows):
        ttk.Label(content, text=label).grid(column=0, row=index * 2, sticky="w", pady=(0, 4))
        ttk.Entry(content, textvariable=var, width=40).grid(
            column=0, row=index * 2 + 1, sticky="ew", pady=(0, 12)
        )
        ttk.Button(content, text="Browse", command=callback).grid(
            column=1, row=index * 2 + 1, sticky="ew", padx=(8, 0), pady=(0, 12)
        )

    numeric_fields = [
        ("Frames per second", fps_var),
        ("Max width (px)", max_width_var),
        ("Start time (s)", start_var),
        ("Duration (s)", duration_var),
        ("Colours", colors_var),
    ]

    base_row = len(path_rows) * 2
    for offset, (label, var) in enumerate(numeric_fields):
        row = base_row + offset * 2
        ttk.Label(content, text=label).grid(column=0, row=row, sticky="w", pady=(0, 4))
        ttk.Entry(content, textvariable=var).grid(
            column=0, row=row + 1, columnspan=2, sticky="ew", pady=(0, 12)
        )

    program_row = base_row + len(numeric_fields) * 2
    ttk.Label(content, text="Backend program").grid(
        column=0, row=program_row, sticky="w", pady=(0, 4)
    )
    program_box = ttk.Combobox(
        content,
        textvariable=program_var,
        values=["imageio", "ImageMagick", "ffmpeg"],
        state="readonly",
    )
    program_box.grid(column=0, row=program_row + 1, columnspan=2, sticky="ew", pady=(0, 12))

    ttk.Label(content, text="Palette optimisation").grid(
        column=0, row=program_row + 2, sticky="w", pady=(0, 4)
    )
    opt_box = ttk.Combobox(
        content,
        textvariable=opt_var,
        values=["nq", "wu"],
        state="readonly",
    )
    opt_box.grid(column=0, row=program_row + 3, columnspan=2, sticky="ew", pady=(0, 12))

    ttk.Label(content, text="Fuzz (%)").grid(
        column=0, row=program_row + 4, sticky="w", pady=(0, 4)
    )
    fuzz_entry = ttk.Entry(content, textvariable=fuzz_var)
    fuzz_entry.grid(column=0, row=program_row + 5, columnspan=2, sticky="ew", pady=(0, 12))

    convert_button = ttk.Button(content, text="Convert", command=perform_conversion)
    convert_button.grid(column=0, row=program_row + 6, columnspan=2, sticky="ew")

    ttk.Label(content, textvariable=status_var, anchor="center").grid(
        column=0, row=program_row + 7, columnspan=2, sticky="ew", pady=(12, 0)
    )

    program_box.bind("<<ComboboxSelected>>", update_option_states)
    update_option_states()

    root.mainloop()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert an MP4 video to a compressed GIF."
    )
    # Positional arguments mirror the two essential paths when called via CLI.
    parser.add_argument(
        "mp4_file",
        nargs="?",
        default="000.mp4",
        help="Path to the input MP4 file (default: 000.mp4).",
    )
    parser.add_argument(
        "gif_file",
        nargs="?",
        default="output_animation.gif",
        help="Path for the output GIF file (default: output_animation.gif).",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=10,
        help="Frames per second for the GIF (lower values reduce file size).",
    )
    parser.add_argument(
        "--max-width",
        type=int,
        default=480,
        help="Shrink the video to this width while keeping the aspect ratio.",
    )
    parser.add_argument(
        "--start",
        type=float,
        help="Start time in seconds if you want to trim the input video.",
    )
    parser.add_argument(
        "--duration",
        type=float,
        help="Duration in seconds to export starting from --start (or 0).",
    )
    parser.add_argument(
        "--colors",
        type=int,
        default=128,
        help="Max colours kept in the GIF palette (2-256).",
    )
    parser.add_argument(
        "--program",
        choices=["imageio", "ImageMagick", "ffmpeg"],
        default="imageio",
        help="Rendering backend used by MoviePy.",
    )
    parser.add_argument(
        "--opt",
        choices=["nq", "wu"],
        default="nq",
        help="Palette optimisation algorithm (ignored by ffmpeg).",
    )
    parser.add_argument(
        "--fuzz",
        type=float,
        help="ImageMagick-only: merge colours within this percentage distance.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch a graphical interface for choosing files and settings.",
    )
    return parser.parse_args()


def main() -> None:
    # Dispatch either the GUI or CLI workflow based on the parsed arguments.
    args = parse_args()
    if args.gui:
        run_gui(args)
        return

    convert_mp4_to_gif(
        args.mp4_file,
        args.gif_file,
        fps=args.fps,
        max_width=args.max_width,
        start_time=args.start,
        duration=args.duration,
        colors=args.colors,
        program=args.program,
        opt=args.opt,
        fuzz=args.fuzz,
    )


if __name__ == "__main__":
    main()
