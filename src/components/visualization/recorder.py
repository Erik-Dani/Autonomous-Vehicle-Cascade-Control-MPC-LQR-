"""
Off-screen recorder: MuJoCo chase camera (left) + top-down map (right),
saved as an animated GIF or, if the file name ends in ``.mp4``, as an H.264
video (needs ``imageio`` and ``imageio-ffmpeg``; much smaller than a GIF).

Requires an OpenGL backend for off-screen rendering. On a headless Linux
machine use ``MUJOCO_GL=osmesa`` (or ``egl``); on Windows/macOS the default
backend works.
"""

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mujoco  # noqa: E402


class GifRecorder:
    def __init__(self, model, path, title, track_rgba, size=420, fps=15, speedup=2.0,
                 max_frames=None, track_stride=6, stream_to=None):
        """``stream_to``: an ``.mp4`` file to write the frames to as they are produced
        (constant memory, for long videos). Otherwise frames are kept until ``save``."""
        self.model = model
        self.path = path
        self.title = title
        self.track_rgba = np.array(track_rgba, dtype=float)
        self.size = size
        self.fps = fps
        self.max_frames = max_frames
        self.track_stride = track_stride
        # simulated seconds between two frames
        self.frame_period = speedup / fps
        self._next_t = 0.0
        self.frames = []
        self.n_frames = 0
        self._writer = None
        if stream_to is not None and str(stream_to).lower().endswith(".mp4"):
            self._writer = self._mp4_writer(stream_to)

        self.renderer = mujoco.Renderer(model, height=size, width=size)
        self.cam = mujoco.MjvCamera()
        self.cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        self.cam.distance = 0.55
        self.cam.elevation = -30.0
        self._azimuth = None

        # --- static part of the map ---
        dpi = 100
        self.fig, self.ax = plt.subplots(figsize=(size / dpi, size / dpi), dpi=dpi)
        self.ax.plot(path[:, 0], path[:, 1], "--", color=track_rgba[:3], lw=1.2, label="reference")
        (self.trail,) = self.ax.plot([], [], "-", color="#d62728", lw=1.4, label="vehicle")
        (self.car,) = self.ax.plot([], [], "o", color="k", ms=5)
        self.ax.set_aspect("equal")
        pad = 0.15
        self.ax.set_xlim(path[:, 0].min() - pad, path[:, 0].max() + pad)
        self.ax.set_ylim(path[:, 1].min() - 0.45, path[:, 1].max() + 0.25)
        self.ax.set_xlabel("x [m]", fontsize=8)
        self.ax.set_ylabel("y [m]", fontsize=8)
        self.ax.tick_params(labelsize=7)
        self.ax.grid(alpha=0.3)
        self.ax.legend(loc="lower right", fontsize=7)
        self.ax.set_title(title, fontsize=10, fontweight="bold")
        self.text = self.ax.text(0.02, 0.03, "", transform=self.ax.transAxes, fontsize=7.5,
                                 family="monospace", va="bottom")
        self.fig.tight_layout()
        self.xs, self.ys = [], []

    # ------------------------------------------------------------------
    def _add_track_markers(self, scene):
        for pt in self.path[::self.track_stride]:
            if scene.ngeom >= scene.maxgeom:
                break
            mujoco.mjv_initGeom(
                scene.geoms[scene.ngeom], type=mujoco.mjtGeom.mjGEOM_SPHERE,
                size=[0.006, 0, 0], pos=np.array([pt[0], pt[1], 0.003]),
                mat=np.eye(3).flatten(), rgba=self.track_rgba)
            scene.ngeom += 1

    def _render_mujoco(self, data, yaw):
        target_az = np.rad2deg(yaw)
        if self._azimuth is None:
            self._azimuth = target_az
        # smooth the camera heading (shortest angular path)
        d = (target_az - self._azimuth + 180.0) % 360.0 - 180.0
        self._azimuth += 0.15 * d
        self.cam.azimuth = self._azimuth
        self.cam.lookat[:] = [data.qpos[0], data.qpos[1], 0.02]
        self.renderer.update_scene(data, camera=self.cam)
        self._add_track_markers(self.renderer.scene)
        return self.renderer.render()

    def _render_map(self, t, v, delta, e_lat):
        self.trail.set_data(self.xs, self.ys)
        self.car.set_data([self.xs[-1]], [self.ys[-1]])
        self.text.set_text(f"t = {t:5.1f} s   v = {v:4.2f} m/s\n"
                           f"steer = {np.rad2deg(delta):5.1f} deg   e_lat = {e_lat * 100:5.2f} cm")
        self.fig.canvas.draw()
        img = np.asarray(self.fig.canvas.buffer_rgba())[..., :3]
        return img

    # ------------------------------------------------------------------
    def update(self, data, x, y, yaw, v, delta, e_lat):
        self.xs.append(x)
        self.ys.append(y)
        if data.time + 1e-9 < self._next_t:
            return
        if self.max_frames is not None and len(self.frames) >= self.max_frames:
            return
        self._next_t += self.frame_period
        left = self._render_mujoco(data, yaw)
        right = self._render_map(data.time, v, delta, e_lat)
        h = min(left.shape[0], right.shape[0])
        frame = np.concatenate([left[:h], right[:h]], axis=1)
        self.n_frames += 1
        if self._writer is not None:
            self._writer.append_data(frame)
        else:                                  # GIF: keep a compact palette image
            from PIL import Image
            self.frames.append(Image.fromarray(frame).quantize(colors=128, method=Image.Quantize.MEDIANCUT,
                                                               dither=Image.Dither.NONE))

    def _mp4_writer(self, filename):
        import imageio.v2 as imageio

        return imageio.get_writer(filename, fps=self.fps, codec="libx264", pixelformat="yuv420p",
                                  macro_block_size=2, quality=7, ffmpeg_params=["-movflags", "+faststart"])

    def save(self, filename):
        if self._writer is not None:          # streamed MP4: just close it
            self._writer.close()
        elif not self.frames:
            print("[GifRecorder] no frames recorded")
            return
        elif filename.lower().endswith(".mp4"):
            with self._mp4_writer(filename) as writer:
                for img in self.frames:
                    writer.append_data(np.asarray(img.convert("RGB")))
        else:
            imgs = self.frames
            imgs[0].save(filename, save_all=True, append_images=imgs[1:], loop=0,
                         duration=int(1000 / self.fps), optimize=True)
        plt.close(self.fig)
        self.renderer.close()
        print(f"[GifRecorder] saved {self.n_frames} frames -> {filename}")
