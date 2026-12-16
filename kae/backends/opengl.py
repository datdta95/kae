"""Optional, headless OpenGL preview of KAE solid geometry. No project I/O."""

from collections.abc import Iterator
from contextlib import contextmanager, ExitStack
from typing import Any
from ..scene.geometry import primitive, Kind
from .blender import RenderError

_VERTEX = """#version 330
in vec3 point, normal, center, angle, size, pigment;
in vec2 surface;
uniform mat4 projection;
out vec3 color, world_normal, world_position;
flat out vec2 material;
void main(){
 vec3 a=radians(angle), c=cos(a), s=sin(a);
 mat3 rx=mat3(1,0,0, 0,c.x,s.x, 0,-s.x,c.x);
 mat3 ry=mat3(c.y,0,-s.y, 0,1,0, s.y,0,c.y);
 mat3 rz=mat3(c.z,s.z,0, -s.z,c.z,0, 0,0,1);
 mat3 r=rz*ry*rx;
 world_position=center+r*(size*point);
 gl_Position=projection*vec4(world_position,1);
 color=pigment;
 material=surface;
 world_normal=r*(normal/size);
}
"""
_FRAGMENT = """#version 330
in vec3 color, world_normal, world_position;
flat in vec2 material;
uniform vec3 camera_position;
out vec4 result;
void main(){
 vec3 n=normalize(world_normal);
 vec3 key=normalize(vec3(-.55,-.68,.84));
 vec3 fill=normalize(vec3(.75,.25,.5));
 vec3 eye=normalize(camera_position-world_position);
 vec3 base=pow(color,vec3(2.2));
 float roughness=material.x, metal=material.y;
 float light=max(0.,dot(n,key));
 float spec=pow(max(0.,dot(n,normalize(key+eye))),mix(112.,5.,roughness));
 vec3 ambient=mix(vec3(.34,.30,.28),vec3(.52,.57,.65),.5+.5*n.z);
 vec3 direct=vec3(.72,.63,.55)*light+.21*max(0.,dot(n,fill));
 vec3 reflected=mix(vec3(.04),base,metal);
 vec3 shaded=base*(ambient+direct*(1.-.78*metal))
   +reflected*spec*light*mix(.88,.23,roughness);
 result=vec4(pow(clamp(shaded,0.,1.),vec3(1./2.2)),1.);
}
"""


def _vertices(kind: Kind, np: Any) -> bytes:
    if kind == "sphere":
        # Subdivide the analytic sphere more finely than the CPU inspection mesh.
        latitude, longitude = np.mgrid[
            -np.pi / 2 : np.pi / 2 : 17j, 0 : np.pi * 2 : 33j
        ]
        grid = np.stack(
            (
                np.cos(latitude) * np.cos(longitude),
                np.cos(latitude) * np.sin(longitude),
                np.sin(latitude),
            ),
            axis=-1,
        )
        points = np.stack(
            [
                grid[:-1, :-1],
                grid[:-1, 1:],
                grid[1:, 1:],
                grid[:-1, :-1],
                grid[1:, 1:],
                grid[1:, :-1],
            ],
            axis=2,
        )
        return np.concatenate((points * 0.5, points), axis=-1).astype("f4").tobytes()
    points, faces = primitive(kind)
    v = np.array(points)
    data = []
    for face in faces:
        a, b, c = v[list(face[:3])]
        normal = np.cross(b - a, c - a)
        for i in range(1, len(face) - 1):
            for j in (face[0], face[i], face[i + 1]):
                data.append([*v[j], *normal])
    return np.asarray(data, dtype="f4").tobytes()


def _matrix(camera: dict, np: Any) -> bytes:
    eye = np.array(camera["position"])
    forward = np.array(camera["target"]) - eye
    forward /= np.linalg.norm(forward)
    up = [0, 0, 1] if abs(forward[2]) < 0.99999 else [0, 1, 0]
    right = np.cross(forward, up)
    right /= np.linalg.norm(right)
    view = np.eye(4)
    view[:3, :3] = [right, np.cross(right, forward), -forward]
    view[:3, 3] = -view[:3, :3] @ eye
    # Horizontal sensor 36 mm. Flip Y for top-down FFmpeg rows.
    zoom = camera["lens_mm"] / 18
    near, far = 0.01, 10000.0
    perspective = np.array(
        [
            [zoom, 0, 0, 0],
            [0, -zoom * 16 / 9, 0, 0],
            [0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)],
            [0, 0, -1, 0],
        ]
    )
    return (perspective @ view).T.astype("f4").tobytes()


class Renderer:
    def __init__(self, ctx: Any, stack: ExitStack, np: Any, width: int, capacity: int):
        self.np = np
        self.name = ctx.info["GL_RENDERER"]

        def keep(resource: Any) -> Any:
            stack.callback(resource.release)
            return resource

        self.ctx = ctx
        self.program = keep(
            ctx.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)
        )
        self.fbo = keep(ctx.simple_framebuffer((width, width * 9 // 16), components=3))
        self.fbo.use()
        ctx.enable(ctx.DEPTH_TEST)
        self.instances = {}
        self.meshes = {}
        self._uploaded: dict[str, bytes] = {}
        self._frame_key: tuple | None = None
        self._frame: bytes | None = None
        for kind in ("sphere", "cylinder", "box"):
            mesh = keep(ctx.buffer(_vertices(kind, np)))
            instances = keep(ctx.buffer(reserve=capacity * 56, dynamic=True))
            self.instances[kind] = instances
            self.meshes[kind] = keep(
                ctx.vertex_array(
                    self.program,
                    [
                        (mesh, "3f 3f", "point", "normal"),
                        (
                            instances,
                            "3f 3f 3f 3f 2f /i",
                            "center",
                            "angle",
                            "size",
                            "pigment",
                            "surface",
                        ),
                    ],
                )
            )

    def draw(self, batches: dict, camera: dict, background: list[float]) -> bytes:
        encoded = {
            kind: (len(rows), self.np.asarray(rows, dtype="f4").tobytes())
            for kind, rows in batches.items()
            if len(rows)
        }
        position = tuple(camera["position"])
        projection = _matrix(camera, self.np)
        frame_key = (tuple(encoded.items()), projection, position, tuple(background))
        if self._frame is not None and frame_key == self._frame_key:
            return self._frame
        self.fbo.clear(*background, depth=1)
        self.program["projection"].write(projection)
        self.program["camera_position"].value = position
        for kind, (count, data) in encoded.items():
            if self._uploaded.get(kind) != data:
                self.instances[kind].write(data)
                self._uploaded[kind] = data
            self.meshes[kind].render(instances=count)
        frame = self.fbo.read(components=3, alignment=1)
        self._frame_key = frame_key
        self._frame = frame
        return frame


@contextmanager
def renderer(width: int, capacity: int) -> Iterator[Renderer]:
    try:
        import moderngl
        import numpy as np
    except ImportError as exc:
        raise RenderError("Install kae[opengl] for story preview") from exc
    with ExitStack() as stack:
        try:
            ctx = moderngl.create_standalone_context(require=330, backend="egl")
            stack.callback(ctx.release)
            engine = Renderer(ctx, stack, np, width, capacity)
        except Exception as exc:
            raise RenderError(f"OpenGL 3.3 EGL unavailable: {exc}") from exc
        try:
            yield engine
        except moderngl.Error as exc:
            raise RenderError(f"OpenGL preview failed: {exc}") from exc
