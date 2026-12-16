"""Clip frame-based lines to the selected range, combining unison speech."""

from . import Story


def timestamp(frame: int) -> str:
    seconds, ms = divmod(round(frame * 1000 / 24), 1000)
    minutes, sec = divmod(seconds, 60)
    return f"00:{minutes:02}:{sec:02},{ms:03}"


def subtitles(story: Story, first: int, frames: int) -> list[str]:
    # Window offsets are zero-based, while published shot frames start at one.
    groups: dict[tuple[int, int, str], list[str]] = {}
    base = 0
    for shot in story.shots:
        for line in shot.dialogue:
            left = max(0, base + line.start - 1 - first)
            right = min(frames, base + line.end - first)
            if left < right:
                groups.setdefault((left, right, line.text), []).append(line.speaker)
        base += shot.frames
    return [
        f"{i}\n{timestamp(start)} --> {timestamp(end)}\n{' & '.join(groups[key])}: {text}\n"
        for i, key in enumerate(sorted(groups), 1)
        for start, end, text in [key]
    ]
