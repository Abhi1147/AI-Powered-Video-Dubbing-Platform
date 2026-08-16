"""ffmpeg-backed media helpers. All video/audio manipulation funnels through here
so there's a single place to swap in a different backend (e.g. GPU-accelerated
encoding) later - Requirement #6 (A/V sync) and bonus GPU acceleration."""
import json
import subprocess


def run_ffmpeg(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *args]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr}")


def probe(path: str) -> dict:
    cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr}")
    return json.loads(result.stdout)


def get_video_duration(path: str) -> float:
    return float(probe(path)["format"]["duration"])


def get_audio_duration(path: str) -> float:
    return float(probe(path)["format"]["duration"])


def extract_audio(video_path: str, output_wav_path: str) -> str:
    run_ffmpeg(["-i", video_path, "-vn", "-ac", "1", "-ar", "16000", output_wav_path])
    return output_wav_path


def generate_silence(output_path: str, duration_seconds: float) -> str:
    run_ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono",
            "-t",
            str(max(duration_seconds, 0.1)),
            output_path,
        ]
    )
    return output_path


def concat_audio_segments(segment_paths: list[str], output_path: str) -> str:
    """Concatenate per-segment dubbed audio clips (already time-stretched/padded
    to align with original timestamps) into one continuous dubbed track."""
    list_file = output_path + ".txt"
    with open(list_file, "w") as f:
        for p in segment_paths:
            f.write(f"file '{p}'\n")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", output_path])
    return output_path


def time_stretch_to_duration(input_path: str, output_path: str, target_duration: float) -> str:
    """Best-effort A/V sync: speed up/slow down synthesized speech to match the
    original segment's duration (Requirement #6). Uses ffmpeg's atempo filter,
    clamped to a natural-sounding range."""
    current = get_audio_duration(input_path)
    if current <= 0 or target_duration <= 0:
        return input_path
    factor = current / target_duration
    factor = max(0.7, min(1.4, factor))  # clamp to avoid unnatural pitch/speed artifacts
    run_ffmpeg(["-i", input_path, "-filter:a", f"atempo={factor:.3f}", output_path])
    return output_path


def mux_video_with_audio(video_path: str, audio_path: str, output_path: str) -> str:
    """Replace the original audio track with the dubbed track, keeping the
    original video stream untouched (Requirement #6)."""
    run_ffmpeg(
        [
            "-i",
            video_path,
            "-i",
            audio_path,
            "-c:v",
            "copy",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-shortest",
            output_path,
        ]
    )
    return output_path


def pad_or_trim_segment(input_path: str, output_path: str, target_duration: float) -> str:
    """Ensure a synthesized segment clip is exactly target_duration long
    (pads with silence or trims) so concatenation stays aligned to the
    original timeline."""
    current = get_audio_duration(input_path)
    if current < target_duration:
        pad = target_duration - current
        run_ffmpeg(
            ["-i", input_path, "-af", f"apad=pad_dur={pad:.3f}", output_path]
        )
    elif current > target_duration:
        run_ffmpeg(["-i", input_path, "-t", str(target_duration), output_path])
    else:
        run_ffmpeg(["-i", input_path, "-c", "copy", output_path])
    return output_path
