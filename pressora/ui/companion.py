"""Pressora's native, session-local character and interaction surfaces."""

import asyncio
from random import uniform
from time import monotonic

import flet as ft
import flet.canvas as cv

from pressora.ui.expressions import Expression, ExpressionController, Interaction, POSES, Pose
from pressora.ui.theme import ACCENT, ACCENT_DARK, TEXT_PRIMARY, EASING, HALO, FLOAT, PANEL_SHADOW, RADIUS


class Companion(ft.Container):
    def __init__(self, size=170, reduced=False, dark=False):
        super().__init__(alignment=ft.alignment.center)
        self.state = Expression.GREETING
        self.dark = dark
        self.pose = POSES[self.state]
        self.reduced = reduced
        self._final_pose: Pose | None = None
        self.generation = 0
        self.paused = False
        self.disposed = False
        self.started = monotonic()
        self.task = None
        self.resize(size)

    def resize(self, size):
        if self.height == size:
            return
        self.height = size
        k = size / 280
        self.k = k
        shell = ["#FFFFFF", "#F9FFFF", "#DFEFF1", "#9FBFC9"]
        teal = ["#65EEE1", "#18ACA8", "#08636D"]

        def part(x, y, w, h, r, color, **kw):
            if isinstance(color, list):
                kw["gradient"] = ft.LinearGradient(
                    begin=ft.alignment.top_left, end=ft.alignment.bottom_right, colors=color
                )
            else:
                kw["bgcolor"] = color
            return ft.Container(left=x*k, top=y*k, width=w*k, height=h*k,
                                border_radius=r*k, **kw)

        def glow(color, blur, dy=0):
            return ft.BoxShadow(color=color, blur_radius=blur*k, offset=ft.Offset(0, dy*k))

        self.eyes = [
            part(x, 80, 17, 33, 9, ["#E4FFFE", "#63F5E5", "#19C4BE"],
                 shadow=glow("#8113EADD", 14))
            for x in (95, 168)
        ]
        def curve(width, height, thickness, smile=False):
            w, h = width*k, height*k
            a, b = (0, h) if smile else (h, 0)
            stroke = ft.Paint(color="#79F7E7", stroke_width=max(1.25, thickness*k),
                              style=ft.PaintingStyle.STROKE, stroke_cap=ft.StrokeCap.ROUND)
            path = cv.Path([cv.Path.MoveTo(0, a), cv.Path.QuadraticTo(w/2, 2*b-a, w, a)], stroke)
            return cv.Canvas([path], width=w, height=h)

        self.arcs = [part(x, 89, 26, 12, 0, None, opacity=0, content=curve(26, 12, 7))
                     for x in (90.5, 163.5)]
        self.brows = [part(x, 68, 28, 5, 3, "#8BEDE8", opacity=0) for x in (89, 162)]
        self.line = part(128, 120, 24, 4, 2, "#79F7E7", opacity=0)
        self.mouth = part(127, 115, 26, 10, 0, None, content=curve(26, 10, 4, True))
        self.heart = ft.Icon(ft.Icons.FAVORITE_ROUNDED, size=22*k, color="white")
        self.head = ft.Stack([
            part(134, 21, 12, 32, 5, teal),
            part(129, 10, 22, 22, 11, teal, shadow=glow("#611DD9CA", 15)),
            part(134, 14, 8, 6, 4, "#DBFFFC"),
            part(26, 81, 40, 51, 19, teal),
            part(214, 81, 40, 51, 19, teal),
            part(39, 36, 202, 134, 63, shell, shadow=glow("#33144658", 16, 8)),
            part(51, 49, 178, 107, 51, ["#AACED1", "#F8FFFF"]),
            part(55, 53, 170, 98, 47, ["#255A69", "#102E42", "#061F32"]),
            part(79, 61, 82, 4, 3, "#39E3FFFE"),
            part(166, 61, 10, 4, 3, "#28E3FFFE"),
            part(64, 70, 148, 72, 36, None, gradient=ft.RadialGradient(
                colors=["#2015DCD0", "#0015DCD0"])),
            part(76, 116, 17, 5, 3, "#A454D6CE"),
            part(187, 116, 17, 5, 3, "#A454D6CE"),
            *self.eyes, *self.arcs, *self.brows, self.mouth, self.line,
        ], width=size, height=180*k, left=0, top=0, clip_behavior=ft.ClipBehavior.NONE)
        self.arms = [part(x, 165, 35, 70, 19, shell, shadow=glow("#20143B4D", 9, 4)) for x in (50, 195)]
        self.body = ft.Stack([
            part(77, 142, 126, 108, 52, shell, shadow=glow("#29147179", 14, 7)),
            *self.arms,
            part(110, 222, 60, 5, 3, "#52C6C2"),
            part(118, 175, 44, 44, 22, ["#A3CDD4", "#FFFFFF"]),
            part(121, 178, 38, 38, 19, teal, shadow=glow("#4914BDB5", 12),
                 content=self.heart,
                 alignment=ft.alignment.center),
            self.head,
        ], width=size, height=size, left=0, top=0, clip_behavior=ft.ClipBehavior.NONE)
        self.halo = part(8, 8, 264, 264, 132, self.pose.color(self.dark))
        self.rim = part(3, 3, 274, 274, 137, None)
        artwork = ft.Stack([
            self.halo,
            part(8, 8, 264, 264, 132, None, gradient=ft.RadialGradient(
                colors=["#70FFFFFF", "#05FFFFFF", "#22FFFFFF"], stops=[0, .8, 1])),
            self.rim,
            part(14, 155, 9, 9, 5, "#68CEC5"),
            part(246, 50, 12, 12, 6, "#79DBCC"),
            part(89, 264, 102, 6, 4, "#26177B82", shadow=glow("#58157881", 14)),
            self.body,
        ], width=size, height=size, clip_behavior=ft.ClipBehavior.NONE)
        self.content = artwork
        self.apply(self.pose)

    def react(self, event: Interaction):
        pose = ExpressionController.choose(event)
        if self.pose != pose:
            self.apply(pose)

    def express(self, state: Expression):
        self.apply(POSES.get(state, POSES[Expression.IDLE]))

    def animation(self, duration):
        return ft.Animation(0 if self.reduced else duration, EASING)

    @property
    def hold_pose(self):
        return self._final_pose is not None

    def show_result(self, pose: Pose):
        self._final_pose = pose
        self.sync_task()
        self.apply(pose)

    def begin_entry(self):
        self._final_pose = None
        self.sync_task()

    def apply(self, pose: Pose):
        if self._final_pose is not None:
            pose = self._final_pose
        if pose != self.pose:
            self.started = monotonic()
        self.pose, self.state = pose, pose.state
        cfg = pose.motion(self.reduced)
        self.heart.semantics_label = "Pressora. " + cfg.description
        color = cfg.color(self.dark)
        self.halo.animate = self.rim.animate = self.animation(HALO)
        self.halo.bgcolor = color
        self.halo.opacity = cfg.intensity
        self.halo.shadow = ft.BoxShadow(blur_radius=22*self.k, color="#55"+color[1:])
        self.rim.border = ft.border.all(max(1, self.k*2), color)
        self.halo.animate_opacity = self.animation(FLOAT)
        self.head.animate_rotation = self.head.animate_offset = self.head.animate_scale = self.animation(340)
        self.head.rotate = cfg.tilt
        self.head.scale = 1.035 if self.state == Expression.LISTENING else 1
        self.head.offset = ft.Offset(0, 0)
        self.body.animate_offset = self.animation(390)
        self.body.offset = ft.Offset(0, cfg.lift)
        self.mouth.animate_scale = self.mouth.animate_opacity = self.animation(cfg.transition)
        self.line.animate_opacity = self.animation(cfg.transition)
        self.line.opacity = 0 if cfg.smile else 1
        self.mouth.opacity = 1 if cfg.smile else 0
        self.mouth.scale = ft.Scale(scale_x=max(10, cfg.smile)/26, scale_y=min(1.25, cfg.smile/26))
        for i, arm in enumerate(self.arms):
            arm.animate_rotation = self.animation(620)
            arm.rotate = ft.Rotate(cfg.arms[i], alignment=ft.Alignment(0, -.65))
        self.face(cfg)
        if self.page:
            self.sync_task()

    def face(self, cfg, blink=False, glance=0):
        for i, (eye, arc, brow) in enumerate(zip(self.eyes, self.arcs, self.brows)):
            curved = cfg.eyes == "curved"
            eye.animate_scale = self.animation(90 if blink else cfg.transition)
            eye.animate_offset = eye.animate_opacity = arc.animate_opacity = self.animation(cfg.transition)
            eye.opacity, arc.opacity = (0, 1) if curved else (1, 0)
            eye.offset = ft.Offset(cfg.gaze+glance, -.16 if cfg.eyes == "thoughtful" else 0)
            height = cfg.openness * (.72 if i and cfg.eyes == "curious" else 1)
            eye.scale = ft.Scale(scale_x=1.18 if cfg.eyes == "focused" else 1,
                                 scale_y=.1 if blink else height)
            brow.animate_opacity = brow.animate_rotation = self.animation(cfg.transition)
            brow.opacity = .95 if cfg.brow else 0
            brow.rotate = cfg.brow * (-1 if i else 1)

    def pause(self, paused):
        self.paused = paused
        if paused:
            self._stop()
        elif not self.disposed:
            self.apply(self.pose)
            self.sync_task()

    def sync_task(self):
        if self.disposed or self.paused or self.reduced or self.hold_pose:
            self._stop()
        elif self.page and not self.task:
            self.generation += 1
            self.task = self.page.run_task(self._idle, self.generation)

    def did_mount(self):
        self.disposed = False
        self.started = monotonic()
        self.sync_task()

    def will_unmount(self):
        self.disposed = True
        self._stop()

    def _stop(self):
        self.generation += 1
        if self.task:
            self.task.cancel()
            self.task = None

    def active(self, generation):
        return (generation == self.generation and not self.paused and not self.disposed and not self.reduced
                and not self.hold_pose and self.page is not None)

    def gesture(self, cfg, peak):
        if cfg.gesture in ("wave", "invite", "explain"):
            i = 0 if cfg.gesture == "explain" else 1
            arm = self.arms[i]
            arm.animate_rotation = self.animation(cfg.duration)
            delta = {"wave": -.56, "invite": -.22, "explain": .25}[cfg.gesture]
            arm.rotate = ft.Rotate(cfg.arms[i]+(delta if peak else 0), ft.Alignment(0, -.65))
        elif cfg.gesture == "nod":
            self.head.animate_offset = self.animation(cfg.duration)
            self.head.offset = ft.Offset(0, .038 if peak else 0)
        elif cfg.gesture == "rise":
            self.body.animate_offset = self.animation(cfg.duration)
            self.body.offset = ft.Offset(0, cfg.lift-(.018 if peak else 0))

    async def _idle(self, generation):
        phase, seen = 0, None
        blink_at = monotonic() + uniform(2.6, 5.4)
        while self.active(generation):
            cfg, stamp = self.pose, self.started
            if seen != stamp and cfg.gesture in ("wave", "nod", "invite", "rise", "explain"):
                seen = stamp
                self.gesture(cfg, True)
                self.update()
                await asyncio.sleep(cfg.duration/1000)
                if not self.active(generation):
                    return
                if stamp != self.started:
                    continue
                self.gesture(cfg, False)
                self.update()
            await asyncio.sleep(uniform(1.52, 2.12))
            if not self.active(generation):
                return
            if stamp != self.started:
                continue
            phase += 1
            if cfg.gesture != "still":
                self.body.animate_offset = self.animation(FLOAT)
                self.body.offset = ft.Offset(0, cfg.lift + uniform(.008, .016)*(-1 if phase%2 else 1))
                if cfg.gesture in ("pulse", "breathe"):
                    self.halo.animate_opacity = self.animation(cfg.duration)
                    self.halo.opacity = cfg.intensity-(.19 if phase%2 else 0)
                if cfg.gesture == "breathe":
                    self.head.animate_rotation = self.animation(1700)
                    self.head.rotate = cfg.tilt + (.055 if phase%2 else 0)
            blink = monotonic() >= blink_at and cfg.eyes != "curved" and cfg.gesture != "still"
            self.face(cfg, blink, .09 if phase%4 == 1 and cfg.gesture != "still" else 0)
            self.update()
            if blink:
                blink_at = monotonic() + uniform(2.6, 5.4)
                await asyncio.sleep(.13)
                if not self.active(generation):
                    return
                if stamp == self.started:
                    self.face(cfg)
                    self.update()


class InteractionPanel(ft.AnimatedSwitcher):
    """Only presents controls supplied by the caller."""

    def __init__(self, reduced=False):
        super().__init__(content=ft.Container(), duration=0 if reduced else 220,
                         reverse_duration=0 if reduced else 160,
                         transition=ft.AnimatedSwitcherTransition.FADE)

    def message(self, text):
        self.content = ft.Text(text, size=18, color=TEXT_PRIMARY,
                               weight=ft.FontWeight.W_600, text_align=ft.TextAlign.CENTER)

    def choices(self, labels, choose):
        self.content = ft.Row([
            ft.OutlinedButton(label, on_click=lambda _, value=label: choose(value))
            for label in labels
        ], wrap=True, alignment=ft.MainAxisAlignment.CENTER)

    def yes_no(self, choose):
        self.choices(["Yes", "No"], choose)

    def processing(self):
        self.content = ft.ProgressRing(width=28, height=28, color=ACCENT)


def dialogue(content):
    return ft.Container(
        content=content, alignment=ft.alignment.center, border_radius=RADIUS,
        padding=ft.padding.symmetric(horizontal=16, vertical=12),
        bgcolor=ft.Colors.SURFACE, border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
        shadow=PANEL_SHADOW,
    )
