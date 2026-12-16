"""Optional shadow atlas and depth-selective compositing for studio previews."""

from contextlib import ExitStack
from typing import Any

_PLANE = """#version 330
out vec2 uv;
void main(){
 uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
 gl_Position=vec4(2.*uv-1.,0.,1.);
}
"""
_FOCUS = """#version 330
in vec2 uv;
uniform sampler2D frame;
out vec4 result;
void main(){
 vec4 c=texture(frame,uv);
 vec3 sum=c.rgb;
 float weight=1.;
 // Alpha holds circle of confusion. Keep in-focus silhouettes out of the blur.
 if(c.a>.03){
  for(int i=0;i<12;i++){
   float a=float(i)*2.39996;
   vec2 delta=vec2(cos(a),sin(a)*1.77778)*sqrt((float(i)+.5)/12.)*.0037*c.a;
   vec4 tap=texture(frame,uv+delta);
   float w=smoothstep(.0,.22,tap.a);
   sum+=tap.rgb*w;
   weight+=w;
  }
 }
 result=vec4(sum/weight,1.);
}
"""


class Cinema:
    def __init__(self, ctx: Any, stack: ExitStack, size: tuple[int, int]) -> None:
        def own(obj: Any) -> Any:
            stack.callback(obj.release)
            return obj

        self.depth = own(ctx.depth_texture((1536, 1536)))
        self.depth.compare_func = ""
        self.depth.repeat_x = self.depth.repeat_y = False
        self.shadow = own(ctx.framebuffer(depth_attachment=self.depth))
        self.color = own(ctx.texture(size, 4))
        self.color.repeat_x = self.color.repeat_y = False
        self.surface = own(
            ctx.framebuffer([self.color], own(ctx.depth_renderbuffer(size)))
        )
        self.target = (
            own(ctx.simple_framebuffer(size, components=4, samples=4))
            if ctx.max_samples >= 4
            else self.surface
        )
        program = own(ctx.program(vertex_shader=_PLANE, fragment_shader=_FOCUS))
        self.quad = own(ctx.vertex_array(program, []))

    def finish(self, ctx: Any, dest: Any) -> None:
        if self.target is not self.surface:
            ctx.copy_framebuffer(self.surface, self.target)
        dest.use()
        dest.clear()
        self.color.use(0)
        self.quad.render(vertices=3)


def sun_matrix(np: Any, focus: list[float], span: float) -> bytes:
    # Snap in light space so a tracking camera does not move the texel grid.
    light = np.array([-0.55, -0.68, 0.84])
    light /= np.linalg.norm(light)
    right = np.cross([0, 0, 1], light)
    right /= np.linalg.norm(right)
    m = np.eye(4)
    m[:3, :3] = [right / span, np.cross(light, right) / span, -light / (4 * span)]
    m[:3, 3] = -m[:3, :3] @ focus
    m[:2, 3] = np.round(m[:2, 3] * 768) / 768
    return m.T.astype("f4").tobytes()
