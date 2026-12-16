"""Read a local asset once and convert that exact input with isolated Blender."""

from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from stat import S_ISREG

from ..core.validation import Invalid, decode, validate
from ..scene.model import ImportRequest, Geometry, Model

MAX_BYTES = 64 * 1024 * 1024
DRIVER = Path(__file__).resolve().parents[1] / "backends" / "blender" / "importer.py"


def read_source(root: Path, request: ImportRequest) -> tuple[str, bytes, str]:
    relative = Path(request.file)
    ext = relative.suffix.lower()
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or "\x00" in request.file
        or ext not in (".glb", ".fbx")
    ):
        raise Invalid(
            "Expected a workspace-relative GLB or binary FBX file", "stdin", "/file"
        )
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise Invalid("Symlinks are not supported", "stdin", "/file")
    stat = path.stat()
    if not S_ISREG(stat.st_mode) or stat.st_size > MAX_BYTES:
        raise Invalid("Expected a regular file up to 64 MiB", "stdin", "/file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    magic = b"glTF\x02\0\0\0" if ext == ".glb" else b"Kaydara FBX Binary  \x00\x1a\x00"
    if len(data) > MAX_BYTES or not data.startswith(magic):
        raise Invalid("Invalid GLB 2.0 or binary FBX header or size", "stdin", "/file")
    digest = sha256(data).hexdigest()
    if request.sha256 and digest != request.sha256:
        raise Invalid("Source SHA-256 mismatch", "stdin", "/sha256")
    return ext, data, digest


def convert(root: Path, request: ImportRequest) -> Model:
    ext, data, digest = read_source(root, request)
    with TemporaryDirectory(prefix="kae-import-") as tmp:
        folder = Path(tmp)
        (folder / ("source" + ext)).write_bytes(data)
        command = [
            "blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--offline-mode",
            "--python-exit-code",
            "1",
            "-P",
            str(DRIVER),
            "--",
            tmp,
        ]
        try:
            result = subprocess.run(
                command,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=120,
            )
        except subprocess.TimeoutExpired as exc:
            raise OSError("Blender import timed out after 120 seconds") from exc
        error = folder / "error.txt"
        output = folder / "geometry.json"
        if error.is_file():
            raise Invalid(error.read_text(encoding="utf-8")[:600], request.file)
        if result.returncode or not output.is_file():
            raise OSError(f"Blender conversion failed (exit {result.returncode})")
        geometry = validate(
            Geometry,
            decode(output.read_text(encoding="utf-8"), request.file),
            request.file,
        )
    return Model(
        **request.model_dump(exclude={"file", "sha256"}),
        format=ext[1:],
        source_sha256=digest,
        geometry=geometry,
    )
