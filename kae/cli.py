"""Non-interactive CLI. JSON mode reserves stdout for a single response."""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .delivery import Film
from .story import Story, Kit, Script
from .story.plan import Plan
from .character.creator import Cast
from .story.stage import stage, render_film
from .production import Episode, dispatch
from .core.config import ConfigError, EngineConfig, load_config
from .core.engine import Engine
from .core.project import Conflict, ProjectManager
from .core.validation import Definition, Invalid, Project, decode, validate
from .core.workspace import initialize_workspace
from .definitions import V2, definition
from .render import Preview, packet, sample
from .render.movie import MovieRequest, standalone_movie
from .render.timeline import Timeline, run as run_timeline
from .backends.blender import render, RenderError

from .library.importer import convert
from .animation.direction import Direction, compile_direction
from .animation.sequence import Sequence
from .library.search import search, words
from .library.motion import MotionPlan, compile_motion
from .scene.model import ImportRequest, Model
from .library.compiler import Action, Expression, Performance, compile_animation
from .library.sound import (
    AudioIntake,
    SoundProfile,
    VoiceProfile,
    intake,
    preview as preview_audio,
)
from .library.store import Library, MODELS, describe

WRITES = (
    "animate",
    "use-character",
    "use-scene",
    "perform",
    "update",
    "add-scene",
    "add-character",
    "add-animation",
)
ACTIONS = (
    "timeline",
    "inspect-timeline",
    "create",
    "info",
    "validate",
    "mesh",
    "sample",
    "preview",
    "movie",
    *WRITES,
)
SCHEMAS = {
    "story": Story,
    "plan": Plan,
    "cast": Cast,
    "kit": Kit,
    "script": Script,
    "direction": Direction,
    "film": Film,
    "episode": Episode,
    "timeline": Timeline,
    "sequence": Sequence,
    "motion": MotionPlan,
    "model-import": ImportRequest,
    "model": Model,
    "project": Project,
    "action": Action,
    "expression": Expression,
    "audio-intake": AudioIntake,
    "voice": VoiceProfile,
    "sound": SoundProfile,
    "performance": Performance,
    "config": EngineConfig,
    "preview": Preview,
    "movie": MovieRequest,
    "scene": Definition,
    "character": Definition,
    "animation": Definition,
}
PRODUCTION = (
    "episode add",
    "episode pack",
    "episode list",
    "episode info",
    "queue add",
    "queue run",
    "queue list",
    "queue info",
    "queue report",
    "queue cache",
    "queue prune",
    "film build",
)
COMMANDS = [
    *PRODUCTION,
    "story plan",
    "story review",
    "story stage",
    "story preview",
    "character build",
    "character create",
    "character skin",
    "character presets",
    "character rig",
    "story assemble",
    "film render",
    "direction compile",
    "capabilities",
    "workspace init",
    "library import model",
    "audio intake",
    "audio preview voice",
    "audio preview sound",
    *(f"library search {kind}" for kind in (*MODELS, "motion")),
    *(
        f"library {op} {kind}"
        for op in ("add", "list", "info")
        for kind in MODELS
        if (op, kind) != ("add", "model")
    ),
    *(f"schema {action} {kind}" for action in ("show", "validate") for kind in SCHEMAS),
    "config validate",
    *(f"project {action}" for action in ACTIONS),
]


class WorkspaceExists(FileExistsError):
    """The operator already has a configuration path."""


class Usage(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise Usage(message)


def parse(args: list[str]) -> argparse.Namespace:
    parser = Parser(
        prog="kae",
        description="Kinetic Animation Engine. Append --json for machine-readable results.",
        allow_abbrev=False,
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "command",
        help="capabilities | story plan/review/stage/preview/assemble | character create/build/rig/skin/presets | direction compile | workspace init | config validate | schema show/validate | library import/add/list/info/search | audio | project | episode | queue | film",
    )
    parser.add_argument(
        "action", nargs="?", help="init | show | " + " | ".join(ACTIONS)
    )
    parser.add_argument(
        "name",
        nargs="?",
        help="project name or schema type (" + ", ".join(SCHEMAS) + ")",
    )
    parser.add_argument(
        "--cache-mib", type=int, help="Soft frame cache budget for queue run"
    )
    parser.add_argument(
        "--reuse-from", type=int, help="Reuse unchanged frames of a completed job"
    )
    parser.add_argument(
        "--width", type=int, choices=(640, 1280, 1920), help="OpenGL preview width"
    )
    parser.add_argument(
        "--union",
        action="store_true",
        help="Union parts with the same material in character build",
    )
    parser.add_argument(
        "--limit", type=int, help="Maximum new frames for queue run or a story clip"
    )
    parser.add_argument("--query", help="Library search terms")
    parser.add_argument("--category", choices=("character", "prop", "environment"))
    parser.add_argument("--license", help="License ID for model or motion search")
    parser.add_argument("--asset", help="Library entry ID")
    parser.add_argument("--id", help="expected project UUID for update")
    parser.add_argument(
        "--revision", type=int, help="expected revision for update via stdin"
    )
    parser.add_argument("--scene", help="scene ID for project mesh")
    parser.add_argument(
        "--schema-version",
        type=int,
        choices=(1, 2),
        help="schema show/validate version",
    )
    parser.add_argument(
        "--clip", help="Animation ID for project sample, preview or movie"
    )
    parser.add_argument("--frame", type=int, help="One-based frame number")
    parser.add_argument(
        "--prune-completed",
        action="store_true",
        help="Remove verified PNG checkpoints after each completed film job",
    )
    return parser.parse_args(args)


def read_object() -> dict:
    """Read a single UTF-8 document from a pipe or file."""
    if sys.stdin.isatty():
        raise Usage("Supply a JSON object on stdin")
    try:
        text = sys.stdin.buffer.read().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Invalid(f"Expected UTF-8 text at byte {exc.start}", "stdin") from exc
    return decode(text, "stdin")


def resolve_models(root: Path, data: dict) -> tuple[dict, list[dict]]:
    """Capture each library model once for a portable scene definition."""
    sources = []
    if data.get("schema_version") == 2 and isinstance(data.get("objects"), list):
        if not isinstance(data.get("models", {}), dict):
            raise Invalid("Expected model snapshots keyed by ID", "stdin", "/models")
        snapshots = dict(data.get("models", {}))
        for obj in data["objects"]:
            if (
                not isinstance(obj, dict)
                or obj.get("kind") != "model"
                or not isinstance(obj.get("model_id"), str)
            ):
                continue
            key = obj["model_id"].strip()
            if key and key not in snapshots:
                model = Library(root, "model").get(key)
                snapshots[key] = model.model_dump(mode="json")
                sources.append({"kind": "model", **describe(model)})
        if snapshots:
            data = data | {"models": snapshots}
    return data, sources


def execute(args: argparse.Namespace, root: Path) -> dict:
    command, action, name = args.command, args.action, args.name
    if args.reuse_from is not None and (
        (command, action) != ("queue", "run") or not 1 <= args.reuse_from < 2**63
    ):
        raise Usage("Use --reuse-from JOB with queue run")
    if args.cache_mib is not None and (
        (command, action) != ("queue", "run") or args.cache_mib < 1
    ):
        raise Usage("Use positive --cache-mib with queue run")
    is_review = (command, action) == ("story", "review")
    is_preview = (command, action) == ("story", "preview")
    is_assembly = (command, action) == ("story", "assemble")
    is_stage = (command, action) == ("story", "stage") or is_preview or is_assembly
    build = (command, action) == ("character", "build")
    if args.width is not None and not (is_preview or is_review):
        raise Usage("--width requires story preview")
    skin = (command, action) == ("character", "skin")
    presets = (command, action) == ("character", "presets")
    if args.union and not build:
        raise Usage("--union requires character build")
    if (
        args.limit is not None
        and not is_stage
        and ((command, action) != ("queue", "run") or not 1 <= args.limit <= 480)
    ):
        raise Usage("Use --limit 1..480 with queue run or story stage --clip")
    if (args.id is not None or args.revision is not None) and not (
        command == "project" and action in WRITES
    ):
        raise Usage("--id and --revision require a project write command")
    if (
        not is_stage
        and not is_review
        and (args.clip is not None or args.frame is not None)
        and not (command == "project" and action in ("sample", "preview", "movie"))
    ):
        raise Usage("--clip and --frame require project sample, preview or movie")
    if command == "project" and action == "movie" and args.frame is not None:
        raise Usage("Movie exports the entire clip. Omit --frame")
    if args.scene is not None and (command, action) != ("project", "mesh"):
        raise Usage("--scene requires project mesh")
    if args.schema_version is not None and command != "schema":
        raise Usage("--schema-version requires a schema command")
    if (command, action) == ("library", "search"):
        if name not in (*MODELS, "motion"):
            raise Usage("Choose a library kind or motion")
        if name not in ("model", "motion") and (
            args.category is not None or args.license is not None
        ):
            raise Usage("Category and license filters apply to models and motions")
        if args.asset is not None and (name != "motion" or not args.asset.strip()):
            raise Usage("Use --asset MODEL_ID for motion search")
        if args.query is not None and not words(args.query):
            raise Usage("Provide a nonempty search term")
        entries = search(
            root, name, args.query or "", args.category, args.license, args.asset
        )
        return {"count": len(entries), "entries": entries}
    if any(v is not None for v in (args.category, args.license, args.query)):
        raise Usage("Filters require library search")
    needs_asset = (command, action) in {
        ("character", "build"),
        ("character", "create"),
        ("story", "plan"),
        ("library", "info"),
        ("audio", "preview"),
        ("project", "use-character"),
        ("project", "use-scene"),
    }
    if skin or (presets and name is not None) or (is_stage and args.asset is not None):
        needs_asset = True
    if args.prune_completed and (command, action) != ("film", "render"):
        raise Usage("--prune-completed applies to film render")
    if needs_asset != (args.asset is not None) or args.asset == "":
        raise Usage(
            "--asset ID applies to character create/build/skin/presets, story plan/review/stage/preview/assemble, library info, audio preview and project use-character/use-scene"
        )
    if (command, action) == ("character", "create"):
        from .character.creator import save_cast

        if name:
            raise Usage("character create --asset KIT")
        cast = validate(Cast, read_object(), "stdin")
        try:
            return save_cast(root, Library(root, "kit").get(args.asset), cast)
        except (Conflict, Invalid):
            raise
        except ValueError as exc:
            raise Invalid(str(exc), "cast") from exc
    if (command, action) == ("story", "plan"):
        from .story.plan import publish

        if name:
            raise Usage("story plan --asset KIT")
        plan = validate(Plan, read_object(), "stdin")
        try:
            return publish(root, plan, Library(root, "kit").get(args.asset))
        except (Conflict, Invalid):
            raise
        except ValueError as exc:
            raise Invalid(str(exc), "plan") from exc
    if is_review:
        from .story.review import review

        if name or not args.clip or args.frame is not None:
            raise Usage("story review --clip SHOT [--width W]")
        story = validate(Story, read_object(), "stdin")
        try:
            return review(root, story, args.clip, args.width or 1280)
        except ValueError as exc:
            raise Invalid(str(exc), "review") from exc
    if (command, action) == ("character", "rig"):
        from .backends.blender.rigify import export_rig

        if not name:
            raise Usage("character rig TEMPLATE")
        try:
            return export_rig(root, name)
        except FileExistsError as exc:
            raise Conflict(str(exc)) from exc
        except ValueError as exc:
            raise Invalid(str(exc), "character") from exc
    if presets:
        from dataclasses import asdict
        from .character.presets import PRESETS, supported

        names = list(PRESETS)
        if name is not None:
            kit = Library(root, "kit").get(args.asset)
            if name not in kit.assets:
                raise Invalid(f"Unknown character {name}", "character")
            names = supported(kit.assets[name])
        return {"fps": 24, "presets": {k: asdict(PRESETS[k]) for k in names}}
    if build or skin:
        from .character.export import export_character

        if not name:
            raise Usage(f"character {action} NAME --asset KIT")
        try:
            return export_character(
                root,
                Library(root, "kit").get(args.asset),
                name,
                args.union,
                skinned=skin,
            )
        except (Conflict, Invalid):
            raise
        except ValueError as exc:
            raise Invalid(str(exc), "character") from exc
    if is_stage:
        if is_assembly and args.clip is not None:
            raise Usage("story assemble takes all shots")
        if is_preview and not args.clip:
            raise Usage("story preview --clip SHOT [--width 640|1280|1920]")
        if (
            name is not None
            or (
                args.clip is None and (args.frame is not None or args.limit is not None)
            )
            or args.clip == ""
            or (args.frame is not None and args.frame < 1)
            or (args.limit is not None and not 1 <= args.limit <= 480)
        ):
            raise Usage("story stage [--clip SHOT [--frame FIRST] [--limit 1..480]]")
        data = read_object()
        if args.asset:
            script = validate(Script, data, "stdin")
            kit = Library(root, "kit").get(args.asset)
            data = script.model_dump() | kit.model_dump(
                include={"materials", "actions", "assets"}
            )
        story = validate(Story, data, "stdin")
        try:
            if is_assembly:
                from .story.preview import assemble

                return assemble(root, story)
            if is_preview:
                from .story.preview import preview

                return preview(
                    root,
                    story,
                    args.clip,
                    args.frame or 1,
                    args.limit or 480,
                    args.width or 1280,
                )
            return stage(root, story, args.clip, args.frame or 1, args.limit)
        except (Conflict, Invalid):
            raise
        except ValueError as exc:
            raise Invalid(str(exc), "stdin") from exc
    if command == "direction":
        if action != "compile" or name is not None:
            raise Usage("Use direction compile with a JSON plan on stdin")
        return compile_direction(validate(Direction, read_object(), "stdin"))
    if command == "audio":
        if action == "intake" and name is None:
            return intake(root, validate(AudioIntake, read_object(), "stdin"))
        if action == "preview" and name in ("voice", "sound"):
            profile = Library(root, name).get(args.asset)
            request = validate(AudioIntake, read_object(), "stdin")
            return preview_audio(root, request, profile)
        raise Usage("Use audio intake or audio preview voice/sound")
    if (command, action) == ("film", "render"):
        if name is not None:
            raise Usage("film render reads a Film on stdin")
        plan = validate(Film, read_object(), "stdin")
        return render_film(root, plan, args.prune_completed)
    if command in ("episode", "queue", "film"):
        if f"{command} {action}" not in PRODUCTION:
            raise Usage("Choose an episode, queue or film action")
        if (action in ("list", "build") and name is not None) or (
            action in ("add", "info", "pack", "report", "cache", "prune") and not name
        ):
            raise Usage("Expected one identifier except for list and build")
        episode = (
            validate(Episode, read_object(), "stdin")
            if (command, action) == ("episode", "add")
            else validate(Film, read_object(), "stdin")
            if command == "film"
            else None
        )
        try:
            return dispatch(
                root,
                command,
                action,
                name,
                args.limit,
                episode,
                args.cache_mib,
                args.reuse_from,
            )
        except (Conflict, Invalid):
            raise
        except ValueError as exc:
            raise Invalid(str(exc), command) from exc
    if command == "library":
        if (action, name) == ("import", "model"):
            request = validate(ImportRequest, read_object(), "stdin")
            model = convert(root, request)
            return Library(root, "model").add(model.model_dump(mode="json"))
        if (action, name) == ("add", "model"):
            raise Usage("Use library import model")
        if name not in MODELS or action not in ("list", "info", "add"):
            raise Usage("Use a library operation and kind from kae capabilities")
        library = Library(root, name)
        if action == "add":
            data = read_object()
            if name == "scene":
                data, _ = resolve_models(root, data)
            return library.add(data)
        if action == "list":
            return {"entries": library.entries()}
        item = library.get(args.asset)
        if isinstance(item, Model):
            return describe(item)
        return describe(item) | {"definition": item.model_dump(mode="json")}
    if command == "capabilities" and action is None:
        return {
            "core_version": __version__,
            "commands": COMMANDS,
            "schema_versions": {key: ([1, 2] if key in V2 else [1]) for key in SCHEMAS},
        }
    if command == "workspace":
        if action != "init" or name is not None:
            raise Usage("Use workspace init without a path in the target directory")
        try:
            initialize_workspace(root)
        except FileExistsError as exc:
            raise WorkspaceExists(
                "config already exists, check it with config validate"
            ) from exc
        return {"path": "config"}
    if command == "schema" and action in ("show", "validate"):
        if name is None:
            raise Usage("Choose a schema: " + ", ".join(SCHEMAS))
        if name not in SCHEMAS:
            raise NotImplementedError("Unknown schema. See kae capabilities")
        if args.schema_version == 2 and name not in V2:
            raise NotImplementedError(f"No v2 schema for {name}")
        if action == "show":
            version = args.schema_version or 1
            model = V2[name] if version == 2 else SCHEMAS[name]
            return {"schema_version": version, "schema": model.model_json_schema()}
        data = read_object()
        if name == "scene":
            data, _ = resolve_models(root, data)
        if name in V2:
            item = definition(name, data, "stdin")
            if (
                args.schema_version is not None
                and args.schema_version != item.schema_version
            ):
                raise Invalid("Unexpected schema version", "stdin", "/schema_version")
            result = {"schema_version": item.schema_version, "valid": True}
            if name == "character" and item.schema_version == 2:
                result["identity_signature"] = item.identity_signature()
            return result
        validate(SCHEMAS[name], data, "stdin")
        return {"schema_version": 1, "valid": True}
    if (command, action, name) == ("config", "validate", None):
        load_config(root)
        return {"valid": True}
    if command != "project" or action not in ACTIONS:
        if (
            command in {"config", "schema", "capabilities", "project"}
            and not name
            and action in {None, "show"}
        ):
            raise Usage("Incomplete command. See kae --help")
        raise NotImplementedError("Unknown operation. See kae capabilities")
    if not name:
        raise Usage("Project name is required")
    manager = ProjectManager(root)
    sources = []
    if action in ("timeline", "inspect-timeline"):
        plan = validate(Timeline, read_object(), "stdin")
        try:
            return run_timeline(root, name, plan, action == "inspect-timeline")
        except ValueError as exc:
            raise Invalid(str(exc), "timeline") from exc
    if action == "create":
        project = manager.create(name)
    elif action == "mesh":
        if not args.scene:
            raise Usage("Supply --scene ID")
        return manager.mesh(name, args.scene)
    elif action in ("sample", "preview", "movie"):
        if not args.clip or (action == "sample" and args.frame is None):
            raise Usage("Supply --clip ID and a --frame for sample")
        project, scene, characters, clip = manager.animation(name, args.clip)
        result = {
            "project_id": project.project_id,
            "revision": project.revision,
            "clip": clip.id,
            "scene_id": scene.id,
        }
        if args.frame is not None and not 1 <= args.frame <= clip.duration_frames:
            raise Usage(f"Frame must be from 1 to {clip.duration_frames}")
        if action == "sample":
            return result | sample(clip, args.frame)
        if action == "movie":
            movie_settings = validate(MovieRequest, read_object(), "stdin")
            try:
                seed = (
                    load_config(root, project.config).seed
                    if movie_settings.cycles
                    else 0
                )
                data = standalone_movie(scene, characters, clip, movie_settings, seed)
            except ValueError as exc:
                raise Invalid(str(exc), "movie") from exc
            return result | render(root, data)
        settings = validate(Preview, read_object(), "stdin")
        config = load_config(root, project.config)
        try:
            data = packet(scene, characters, clip, settings, config.seed, args.frame)
        except ValueError as exc:
            raise Invalid(str(exc), "preview") from exc
        return result | render(root, data)
    elif action in WRITES:
        if not args.id or not args.revision or args.revision < 1:
            raise Usage("Supply --id and --revision")
        if action in ("use-character", "use-scene"):
            kind = action.removeprefix("use-")
            item = Library(root, kind).get(args.asset)
            sources.append({"kind": kind, **describe(item)})
            data = item.model_dump(mode="json")
            action = "add-" + kind
        else:
            data = read_object()
        if action == "add-scene":
            data, models = resolve_models(root, data)
            sources.extend(models)
        if action == "animate":
            plan = validate(MotionPlan, data, "stdin")
            current, scene, _ = manager.scene(name, plan.scene_id)
            if current.project_id != args.id or current.revision != args.revision:
                raise Conflict("Read project info again and reconcile changes")
            try:
                clip = compile_motion(root, scene, plan)
            except Invalid:
                raise
            except ValueError as exc:
                raise Invalid(str(exc), "stdin", "/bindings") from exc
            sources.extend(
                track.model_dump(exclude={"frames", "counts"})
                for track in clip.skeletal
            )
            data = clip.model_dump(mode="json")
            action = "add-animation"
        if action == "perform":
            plan = validate(Performance, data, "stdin")
            _, scene, _ = manager.scene(name, plan.scene_id)
            clips = {}
            for kind in ("action", "expression"):
                library = Library(root, kind)
                ids = sorted({getattr(binding, kind) for binding in plan.bindings})
                clips[kind] = {key: library.get(key) for key in ids}
                sources.extend(
                    {"kind": kind, **describe(item)} for item in clips[kind].values()
                )
            try:
                clip = compile_animation(
                    plan, scene, clips["action"], clips["expression"]
                )
            except ValueError as exc:
                raise Invalid(str(exc), "stdin", "/bindings") from exc
            data = clip.model_dump(mode="json")
            action = "add-animation"
        if action == "update":
            project = manager.update(name, args.id, args.revision, data)
        else:
            project = manager.add_definition(
                name, args.id, args.revision, action.removeprefix("add-"), data
            )
    elif action == "info":
        project = manager.info(name)
    else:
        project = manager.load(name, refresh=True)
    result = project.model_dump() | {"path": f"projects/{name}"}
    if action == "validate":
        engine = Engine(root, overrides=project.config)
        engine.initialize()
        try:
            engine.start()
            engine.events.publish("project.validated", project.project_id)
            result["valid"] = True
        finally:
            engine.shutdown()
    if sources:
        result["sources"] = sources
    if manager.warning:
        result["warnings"] = [manager.warning]
    return result


def failure(exc: Exception) -> tuple[int, dict]:
    mapping = {
        RenderError: (1, "RENDER_FAILED"),
        Usage: (2, "USAGE_ERROR"),
        Invalid: (2, "VALIDATION_FAILED"),
        ConfigError: (2, "VALIDATION_FAILED"),
        UnicodeError: (2, "VALIDATION_FAILED"),
        Conflict: (4, "CONFLICT"),
        WorkspaceExists: (4, "WORKSPACE_EXISTS"),
        FileExistsError: (4, "PROJECT_EXISTS"),
        FileNotFoundError: (3, "NOT_FOUND"),
        NotImplementedError: (5, "UNSUPPORTED_OPERATION"),
        OSError: (1, "IO_ERROR"),
    }
    status, code = next(
        (v for t, v in mapping.items() if isinstance(exc, t)), (1, "INTERNAL_ERROR")
    )
    error = {"code": code, "message": str(exc)}
    for key in ("file", "pointer", "line", "column"):
        if getattr(exc, key, None) is not None:
            error[key] = getattr(exc, key)
    return status, error


def main() -> int:
    """Run one command from the current workspace."""
    args = sys.argv[1:]
    machine = "--json" in args
    if machine:
        args.remove("--json")
    try:
        if machine and any(arg in {"-h", "--help", "--version"} for arg in args):
            raise Usage("Use capabilities --json for version and commands")
        data = execute(parse(args), Path.cwd())
        status = 0
        response = {"ok": True, "data": data}
    except Exception as exc:
        status, error = failure(exc)
        response = {"ok": False, "error": error}
    if machine:
        payload = json.dumps(
            {"contract_version": "1", **response}, ensure_ascii=False, allow_nan=False
        )
        sys.stdout.buffer.write(
            (payload + "\n").encode("utf-8", errors="backslashreplace")
        )
    elif status:
        print(response["error"]["message"], file=sys.stderr)
    else:
        print(
            json.dumps(response["data"], indent=2, ensure_ascii=False, allow_nan=False)
        )
    return status
