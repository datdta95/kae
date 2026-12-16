"""Assemble the 30 local previews and verify the English film against its script."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from animate import BASE, FOLDER, SCENES


def media(path: Path) -> dict:
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_name,width,height,nb_frames,avg_frame_rate,duration,start_time:chapter=start_time,end_time:chapter_tags=title",
                "-of",
                "json",
                path,
            ]
        )
    )


def caption(i: int, title: str, start: float, end: float) -> Path:
    original = FOLDER / f"part-{i:02}.mp4"
    out = FOLDER / f"caption-{i:02}.mp4"
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    alpha = f"min(1,max(0,min((t-{start})/0.55,({end}-t)/0.6)))"
    draw = f"drawtext=fontfile={font}:text='{title}':fontsize=49:x=(w-text_w)/2:y=88:fontcolor=white:bordercolor=0x342659:borderw=4:shadowy=4:shadowcolor=0x392449@0.4:alpha='{alpha}'"
    if i:
        draw += ",fade=t=out:st=9.4:d=0.6"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-y",
            "-v",
            "error",
            "-i",
            original,
            "-vf",
            draw,
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            out,
        ],
        check=True,
    )
    return out


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    script = (BASE / "story.txt").read_text().splitlines()
    titles = [s[2:].title() for s in script if s.startswith("#")]
    lines = json.loads((FOLDER / "lines.json").read_text())
    assert [row["speaker"] + "|" + row["text"] for row in lines] == [
        s for s in script if "|" in s
    ]
    assert all(0 <= line["start"] < line["end"] <= 300 for line in lines)
    assert all(a["end"] <= b["start"] for a, b in zip(lines, lines[1:]))
    metadata = FOLDER / "chapters.txt"
    with metadata.open("w") as f:
        print(";FFMETADATA1\ntitle=The Little Bunny and the Lost Star", file=f)
        for start, end, title in zip(SCENES, SCENES[1:] + [300], titles, strict=True):
            print(
                f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={start * 1000}\nEND={end * 1000}\ntitle={title}",
                file=f,
            )
    clips = []
    for i in range(30):
        path = FOLDER / f"part-{i:02}.mp4"
        stream = media(path)["streams"][0]
        assert (int(stream["nb_frames"]), float(stream["duration"])) == (240, 10), path
        clips.append(path)
    clips[0] = caption(0, "The Little Bunny and the Lost Star", 0, 5.5)
    clips[-1] = caption(29, "The End", 6.75, 10)
    listing = FOLDER / "clips.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in clips))
    movie = out / "bunny.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            listing,
            "-i",
            FOLDER / "mixed.wav",
            "-i",
            FOLDER / "bunny.en.srt",
            "-f",
            "ffmetadata",
            "-i",
            metadata,
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-map",
            "2:s",
            "-map_metadata",
            "3",
            "-map_chapters",
            "3",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-b:a",
            "160k",
            "-c:s",
            "mov_text",
            "-metadata:s:a:0",
            "language=eng",
            "-metadata:s:s:0",
            "language=eng",
            "-disposition:s:0",
            "0",
            "-movflags",
            "+faststart",
            movie,
        ],
        check=True,
    )
    report = media(movie)
    v, a, subs = report["streams"][:3]
    assert v["nb_frames"] == "7200" and v["avg_frame_rate"] == "24/1"
    assert float(a["duration"]) == float(v["duration"]) == 300
    assert subs["codec_name"] == "mov_text"
    assert [float(c["start_time"]) for c in report["chapters"]] == SCENES
    subprocess.run(
        [
            "ffmpeg",
            "-xerror",
            "-v",
            "error",
            "-i",
            movie,
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    report.update(
        lines=len(lines),
        sha256=hashlib.sha256(movie.read_bytes()).hexdigest(),
        renderer="Orthographic software preview, KAE direction plans",
        voices="Offline eSpeak NG",
    )
    (out / "report.json").write_text(json.dumps(report, indent=2))
    for name in ["bunny.en.srt", "lines.json"]:
        (out / name).write_bytes((FOLDER / name).read_bytes())
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            "241",
            "-i",
            movie,
            "-frames:v",
            "1",
            out / "poster.png",
        ],
        check=True,
    )
    print(report)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
