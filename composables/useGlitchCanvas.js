import { onMounted, onUnmounted } from "vue";

// Draws short bursts of glitch over a still portrait. Source image: color photo in
// the top half, person mask in the bottom half (white = person).
// The canvas is transparent wherever the photo should stay black and white, so the
// <img> underneath is always the resting state and the fallback.

const ROOM = 0;
const PERSON = 1;
const EVERYTHING = 2;

// [duration ms, layer to color, row jitter 0-1]. A null layer shows the still photo.
export const GLITCH_TIMELINE = [
  [2000, null],
  [140, PERSON, 1],
  [200, null],
  [140, PERSON, 1],
  [140, null],
  [150, ROOM, 1],
  [140, ROOM, 1],
  [140, ROOM, 1],
  [500, null],
  [140, PERSON, 1],
  [150, PERSON, 1],
  [140, PERSON, 1],
  [16000, null],
  [150, ROOM, 1],
  [140, ROOM, 1],
  [500, null],
  [140, PERSON, 0.4],
  [500, null],
  [2000, EVERYTHING, 0],
  [150, EVERYTHING, 1],
];

const VERTEX = `
attribute vec2 position;
varying vec2 uv;
void main() {
  uv = vec2(position.x, 1.0 - position.y) * 0.5 + vec2(0.5, 0.0);
  gl_Position = vec4(position, 0.0, 1.0);
}`;

const FRAGMENT = `
precision highp float;
varying vec2 uv;
uniform sampler2D source;
uniform float layer;
uniform float jitter;
uniform float seed;

float hash(vec2 p) {
  p = fract(p * vec2(0.1031, 0.1030) + seed * 0.0137);
  p += dot(p, p.yx + 33.33);
  return fract((p.x + p.y) * p.x * 43.7);
}

void main() {
  float row = floor(uv.y * 180.0);
  float band = floor(uv.y * 24.0);
  float torn = step(0.45, hash(vec2(row, 7.0)));
  float shift = (hash(vec2(row, 1.0)) - 0.5) * 0.032 * torn
    + (hash(vec2(band, 3.0)) - 0.5) * 0.012;
  vec2 at = vec2(clamp(uv.x + shift * jitter, 0.0, 1.0), clamp(uv.y, 0.002, 0.998));

  vec3 color = texture2D(source, vec2(at.x, at.y * 0.5)).rgb;
  float person = texture2D(source, vec2(at.x, 0.5 + at.y * 0.5)).r;
  float alpha = layer > 1.5 ? 1.0 : (layer > 0.5 ? person : 1.0 - person);

  // Bright dashes, and rows that drop back to black and white.
  float dash = step(0.95, hash(vec2(floor(uv.x * 48.0), row + 11.0)));
  color += dash * 0.18 * jitter;
  alpha *= 1.0 - 0.75 * jitter * step(0.84, hash(vec2(row, 5.0)));

  gl_FragColor = vec4(min(color, 1.0) * alpha, alpha);
}`;

function createRenderer(canvas, image) {
  const gl = canvas.getContext("webgl", { alpha: true, antialias: false });
  if (!gl) return null;

  const program = gl.createProgram();
  for (const [type, source] of [
    [gl.VERTEX_SHADER, VERTEX],
    [gl.FRAGMENT_SHADER, FRAGMENT],
  ]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);

  // One oversized triangle covers the canvas.
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, "position");
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);

  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image);
  for (const [name, value] of [
    [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
    [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
    [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
    [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
  ]) {
    gl.texParameteri(gl.TEXTURE_2D, name, value);
  }

  const uniform = (name) => gl.getUniformLocation(program, name);
  const layerAt = uniform("layer");
  const jitterAt = uniform("jitter");
  const seedAt = uniform("seed");

  return {
    draw(layer, jitter, seed) {
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform1f(layerAt, layer);
      gl.uniform1f(jitterAt, jitter);
      gl.uniform1f(seedAt, seed);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    destroy: () => gl.getExtension("WEBGL_lose_context")?.loseContext(),
  };
}

export function useGlitchCanvas(canvasRef, src) {
  let renderer = null;
  let observer = null;
  let motion = null;
  let timer = null;
  let step = 0;
  let onScreen = false;
  let loading = false;
  let disposed = false;

  const stop = () => {
    clearTimeout(timer);
    timer = null;
    if (canvasRef.value) canvasRef.value.style.visibility = "hidden";
  };

  const play = () => {
    const [duration, layer, jitter] = GLITCH_TIMELINE[step];
    if (layer !== null) renderer.draw(layer, jitter, Math.floor(Math.random() * 1000));
    canvasRef.value.style.visibility = layer === null ? "hidden" : "visible";
    step = (step + 1) % GLITCH_TIMELINE.length;
    timer = setTimeout(play, duration);
  };

  const load = async () => {
    loading = true;
    try {
      const image = new Image();
      image.src = src;
      await image.decode();
      if (disposed || !canvasRef.value) return;
      renderer = createRenderer(canvasRef.value, image);
      canvasRef.value.addEventListener("webglcontextlost", () => {
        renderer = null;
        stop();
      });
    } catch {
      // The still photo is already on screen; leave it there.
    }
    update();
  };

  // Runs only while the portrait is visible and motion is welcome. The effect image
  // is not requested until then.
  const update = () => {
    if (disposed) return;
    const allowed = onScreen && !document.hidden && !motion.matches;
    if (!allowed) stop();
    else if (renderer && timer === null) {
      step = 0;
      play();
    } else if (!renderer && !loading) load();
  };

  const start = () => {
    if (disposed || !canvasRef.value) return;
    motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    motion.addEventListener("change", update);
    document.addEventListener("visibilitychange", update);
    observer = new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting;
      update();
    });
    observer.observe(canvasRef.value);
  };

  onMounted(() => {
    // Never compete with the page's own loading.
    if (document.readyState === "complete") start();
    else window.addEventListener("load", start, { once: true });
  });

  onUnmounted(() => {
    disposed = true;
    clearTimeout(timer);
    window.removeEventListener("load", start);
    document.removeEventListener("visibilitychange", update);
    motion?.removeEventListener("change", update);
    observer?.disconnect();
    renderer?.destroy();
  });
}
