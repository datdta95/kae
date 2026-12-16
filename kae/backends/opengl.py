"""Optional, headless OpenGL preview of KAE solid geometry. No project I/O."""

from collections.abc import Iterator
from contextlib import contextmanager, ExitStack
from typing import Any
from ..scene.geometry import primitive, Kind
from .blender import RenderError
from .cinema import Cinema, sun_matrix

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
uniform bool studio;
uniform bool cinema, depth_pass;
uniform mat4 sun;
uniform sampler2D shadow_map;
uniform vec3 focus, tint;
float visibility(vec3 n,vec3 key){
 vec3 p=(sun*vec4(world_position,1.)).xyz*.5+.5;
 if(any(lessThan(p,vec3(.002))) || any(greaterThan(p,vec3(.998)))) return 1.;
 float bias=.00038+.00075*(1.-max(0.,dot(n,key)));
 float occlusion=0.;
 for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++){
   float z=texture(shadow_map,p.xy+vec2(i,j)*.00083).r;
   occlusion+=step(z+bias,p.z);
 }
 return 1.-.73*occlusion/9.;
}
uniform int contact_count;
uniform vec4 contacts[16];
out vec4 result;

vec3 ggx(vec3 n, vec3 v, vec3 l, vec3 base, float rough, float metal) {
 vec3 h=normalize(v+l);
 float nv=max(dot(n,v),.001), nl=max(dot(n,l),0.);
 float nh=max(dot(n,h),0.), vh=max(dot(v,h),0.);
 float alpha=rough*rough, a2=alpha*alpha;
 float denom=nh*nh*(a2-1.)+1.;
 float distribution=a2/(3.14159265*denom*denom);
 float k=(rough+1.)*(rough+1.)/8.;
 float visibility=(nv/(nv*(1.-k)+k))*(nl/(nl*(1.-k)+k));
 vec3 f0=mix(vec3(.04),base,metal);
 vec3 fresnel=f0+(1.-f0)*pow(1.-vh,5.);
 vec3 diffuse=(1.-fresnel)*(1.-metal)*base/3.14159265;
 return (diffuse+distribution*visibility*fresnel/max(4.*nv*nl,.001))*nl;
}

float contact_shadow(vec3 n) {
 if (n.z<.95 || abs(world_position.z)>.025) return 1.;
 float light=1.;
 for (int i=0; i<contact_count; ++i) {
   vec4 caster=contacts[i];
   vec2 delta=(world_position.xy-caster.xy)/caster.z;
   float shade=caster.w*(1.-smoothstep(.12,1.,dot(delta,delta)));
   light=min(light,1.-shade);
 }
 return light;
}
void main(){
 if(depth_pass) return;
 vec3 n=normalize(world_normal);
 vec3 key=normalize(vec3(-.55,-.68,.84));
 vec3 fill=normalize(vec3(.75,.25,.5));
 vec3 eye=normalize(camera_position-world_position);
 vec3 base=pow(color,vec3(2.2));
 float roughness=material.x, metal=material.y;
 if (studio) {
   float rough=max(roughness,.12);
   vec3 rim=normalize(vec3(.05,.8,.65));
   vec3 ambient=base*mix(vec3(.29,.22,.18),vec3(.48,.56,.69),.5+.5*n.z);
   float sunlit=cinema ? visibility(n,key) : 1.;
   vec3 lighting=ggx(n,eye,key,base,rough,metal)*vec3(3.25,2.94,2.61)*sunlit
       +ggx(n,eye,fill,base,rough,metal)*vec3(.7,.85,1.05);
   vec3 edge=vec3(.72,.8,1.)*.26*pow(1.-max(0.,dot(n,eye)),2.)
       *max(dot(n,rim),0.);
   vec3 shaded=max(vec3(0.),(ambient+lighting+edge)*contact_shadow(n));
   result=vec4(pow(shaded/(1.+.68*shaded),vec3(1./2.2)),1.);
   if(cinema){
     vec3 axis=normalize(focus-camera_position);
     float behind=dot(world_position-focus,axis);
     float haze=smoothstep(.9,9.,behind);
     result.rgb=mix(result.rgb*vec3(1.035,1.01,.995),vec3(.78,.91,.99),haze*.57);
     result.rgb*=tint;
     result.a=smoothstep(.84,4.5,behind);
   }
   return;
 }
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


def _contacts(batches: dict) -> list[list[float]]:
    candidates = []
    for rows in batches.values():
        for row in rows:
            x, y, z = row[:3]
            sx, sy, sz = row[6:9]
            if z <= 0:
                continue
            lift = max(0.0, z - sz / 2)
            radius = max(sx, sy) / 2
            if lift > 1.5 * max(radius, sz / 2):
                continue
            strength = 0.48 / (1 + 3 * lift / max(radius, 0.01))
            candidates.append(
                [x + lift * 0.3, y + lift * 0.36, radius + 0.2 * lift, strength]
            )
    return sorted(candidates, key=lambda caster: -caster[3])[:16]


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
        self._stack = stack
        self._msaa = None
        self._cinema: Cinema | None = None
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

    def draw(
        self,
        batches: dict,
        camera: dict,
        background: list[float],
        studio: bool = False,
        cinema: bool = False,
        daylight: str = "day",
    ) -> bytes:
        encoded = {
            kind: (len(rows), self.np.asarray(rows, dtype="f4").tobytes())
            for kind, rows in batches.items()
            if len(rows)
        }
        position = tuple(camera["position"])
        camera_key = (position, tuple(camera["target"]), camera["lens_mm"])
        if getattr(self, "_camera_key", None) != camera_key:
            self._projection = _matrix(camera, self.np)
            self._camera_key = camera_key
        frame_key = (
            tuple(encoded.items()),
            camera_key,
            tuple(background),
            studio,
            cinema,
            daylight,
        )
        if self._frame is not None and frame_key == self._frame_key:
            return self._frame
        # Allocate the multisampled surface only for studio shots.
        target = self.fbo
        if cinema:
            if not studio:
                raise ValueError("Cinema requires studio mode")
            if self._cinema is None:
                self._cinema = Cinema(self.ctx, self._stack, self.fbo.size)
            target = self._cinema.target
        elif studio and self.ctx.max_samples >= 4:
            if self._msaa is None:
                self._msaa = self.ctx.simple_framebuffer(
                    self.fbo.size, components=3, samples=4
                )
                self._stack.callback(self._msaa.release)
            target = self._msaa
        for kind, (_, data) in encoded.items():
            if self._uploaded.get(kind) != data:
                self.instances[kind].write(data)
                self._uploaded[kind] = data
        self.program["tint"].value = {
            "day": (1, 1, 1),
            "sunset": (1.08, 0.81, 0.66),
            "night": (0.47, 0.56, 0.82),
            "overcast": (0.79, 0.86, 0.98),
        }[daylight]
        self.program["cinema"].value = cinema
        if cinema and self._cinema:
            focus = camera["target"]
            span = max(
                5.0,
                float(self.np.linalg.norm(self.np.array(position) - focus))
                * 32
                / camera["lens_mm"],
            )
            sun = sun_matrix(self.np, focus, span)
            self._cinema.color.use(1)
            self._cinema.shadow.use()
            self._cinema.shadow.clear(depth=1)
            self.program["projection"].write(sun)
            self.program["depth_pass"].value = True
            for kind, (count, _) in encoded.items():
                self.meshes[kind].render(instances=count)
            self.program["depth_pass"].value = False
            self.program["sun"].write(sun)
            self.program["focus"].value = tuple(focus)
            self.program["shadow_map"].value = 1
            self._cinema.depth.use(1)
        target.use()
        target.clear(*background, depth=1)
        self.program["projection"].write(self._projection)
        self.program["studio"].value = studio
        if studio:
            contacts = _contacts(batches)
            self.program["contact_count"].value = len(contacts)
            if contacts:
                padded = contacts + [[0.0, 0.0, 0.0, 0.0]] * (16 - len(contacts))
                self.program["contacts"].write(
                    self.np.asarray(padded, dtype="f4").tobytes()
                )
        self.program["camera_position"].value = position
        for kind, (count, _) in encoded.items():
            self.meshes[kind].render(instances=count)
        if cinema and self._cinema:
            self._cinema.finish(self.ctx, self.fbo)
        elif target is not self.fbo:
            self.ctx.copy_framebuffer(self.fbo, target)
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
