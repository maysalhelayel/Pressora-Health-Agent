"""Shared, session-local presentation for saved readings and historical reviews."""
from dataclasses import dataclass
from typing import Callable

import flet as ft

from pressora.ui.companion import Companion
from pressora.ui.expressions import ExpressionController, Interaction
from pressora.ui.theme import (
    ACCENT, ACCENT_SOFT, BACKGROUND, BORDER, FADE, GAP, RADIUS, SHADOW, SURFACE,
    TEXT_PRIMARY, TEXT_SECONDARY, TOUCH, FOCUS, BODY, ICON,
)


class Preferences:
    def __init__(self, page=None):
        self.page = page
        self.storage = getattr(page, "client_storage", None)
        self.motion = {"reduced": self.read("reduced")}
        self.dark = self.read("dark")
        self.double = bool(self.storage and self.storage.get("pressora.visual.large") == "double")
        self.large = self.double or self.read("large")

    def read(self, key):
        return bool(self.storage and self.storage.get("pressora.visual." + key) is True)

    def save(self):
        if self.storage:
            for key, value in (("dark", self.dark), ("large", "double" if self.double else self.large),
                               ("reduced", self.motion["reduced"])):
                self.storage.set("pressora.visual." + key, value)

    @property
    def scale(self):
        return 2 if self.large and self.double else 1.25 if self.large else 1

    @property
    def width(self):
        return getattr(self.page, "width", None) or 390

    @property
    def height(self):
        return getattr(self.page, "height", None) or 844

    @property
    def reduced(self):
        return self.motion["reduced"]

    def text(self, value, size=16, color=TEXT_PRIMARY, bold=False, **kw):
        return ft.Text(value, size=size*self.scale, color=color,
                       weight=ft.FontWeight.W_600 if bold else None, **kw)


@dataclass
class Routes:
    home: Callable
    trends: Callable
    new: Callable
    history: Callable
    profile: Callable


def column(items, spacing=8):
    return ft.Column(items, tight=True, spacing=spacing,
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH)


def card(*items, pad=14):
    return ft.Container(column(list(items)), bgcolor=SURFACE, border_radius=RADIUS,
                        padding=pad, shadow=SHADOW, border=ft.border.all(1, BORDER))


def heading(p, icon, label, size=17):
    return ft.Row([ft.Icon(icon, color=ACCENT, size=size+5),
                   p.text(label, size, bold=True, expand=True)], spacing=8)


def button(p, label, action, icon=None, primary=False):
    return ft.ElevatedButton(label, icon=icon, height=104 if p.double else 60 if p.large else TOUCH, on_click=lambda _: action(),
        style=ft.ButtonStyle(bgcolor=ACCENT if primary else SURFACE,
                             color=ft.Colors.ON_PRIMARY if primary else ACCENT,
                             side=FOCUS, padding=ft.padding.symmetric(vertical=12, horizontal=10),
                             text_style=ft.TextStyle(size=BODY*p.scale, weight=ft.FontWeight.W_600),
                             elevation=0,
                             shape=ft.RoundedRectangleBorder(radius=22)))


def target_text(low, high, unit):
    if low is None and high is None:
        return "No target set"
    if low is None:
        return f"At most {high} {unit}"
    if high is None:
        return f"At least {low} {unit}"
    return f"{low}–{high} {unit}"


def focus_style(p, radius, background=None):
    return ft.ButtonStyle(
        padding=0, bgcolor=background, animation_duration=0 if p.reduced else 160,
        shape=ft.RoundedRectangleBorder(radius=radius),
        side=FOCUS,
    )


class Appear(ft.Container):
    def __init__(self, content, reduced):
        super().__init__(content, opacity=1 if reduced else .78,
                         animate_opacity=None if reduced else ft.Animation(FADE, ft.AnimationCurve.EASE_IN_OUT))

    def did_mount(self):
        if self.animate_opacity:
            self.opacity = 1
            self.update()


class Review(ft.Container):
    """The middle column alone scrolls. Header and navigation consume real space."""

    def __init__(self, prefs, routes, title, message, body, active, pose=None):
        super().__init__(bgcolor=BACKGROUND, alignment=ft.alignment.top_center)
        self.prefs, self.routes, self.title = prefs, routes, title
        self.message, self.body, self.active = message, body, active
        self.robot = Companion(reduced=prefs.reduced, dark=prefs.dark)
        self.robot.apply(pose or ExpressionController.choose(Interaction.HISTORY))
        self.scroll_body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=GAP,
                                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.avatar = ft.Container(self.robot)
        self.companion = ft.Row([self.avatar])
        self.frame = ft.Column(horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.bounds = ft.Container(self.frame, width=960)
        self.content = ft.SafeArea(self.bounds)
        self.resize()

    def toggle(self, key):
        p = self.prefs
        if key == "reduced":
            p.motion[key] = not p.reduced
        elif key == "large":
            p.large, p.double = not p.double, p.large and not p.double
        else:
            setattr(p, key, not getattr(p, key))
        p.save()
        if p.page:
            p.page.theme_mode = ft.ThemeMode.DARK if p.dark else ft.ThemeMode.LIGHT
        self.resize()
        if p.page:
            p.page.update()

    def resize(self):
        p = self.prefs
        self.height = p.height
        compact = p.height < 680 or p.width < 360
        size = 54 if compact else (98 if p.width >= 720 else 80)
        self.robot.dark = p.dark
        self.robot.reduced = p.reduced
        self.robot.sync_task()
        self.robot.resize(size)
        self.robot.apply(self.robot.pose)

        def option(key, icon, name):
            return ft.IconButton(icon, tooltip=name, icon_color=ACCENT, width=TOUCH, height=TOUCH,
                                 on_click=lambda _: self.toggle(key))

        header = ft.Row([
            ft.Icon(ft.Icons.MONITOR_HEART_ROUNDED, color=ACCENT, size=ICON),
            ft.Text("Pressora", size=17 if compact else 20, color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD, expand=True),
            option("large", ft.Icons.TEXT_FIELDS, "Standard text" if p.double else "Double text" if p.large else "Larger text"),
            option("reduced", ft.Icons.MOTION_PHOTOS_OFF if not p.reduced else ft.Icons.MOTION_PHOTOS_ON,
                   "Enable motion" if p.reduced else "Reduce motion"),
            option("dark", ft.Icons.LIGHT_MODE_OUTLINED if p.dark else ft.Icons.DARK_MODE_OUTLINED,
                   "Light mode" if p.dark else "Dark mode"),
        ], spacing=2)
        self.avatar.width = size
        self.companion.controls = [
            self.avatar,
            ft.Container(p.text(self.message, 15, bold=True), expand=True, padding=10,
                         bgcolor=SURFACE, border_radius=18, shadow=SHADOW),
        ]
        self.scroll_body.controls = [
            heading(p, ft.Icons.QUERY_STATS if self.active == "Trends" else ft.Icons.TRACK_CHANGES,
                    self.title, 23),
            *[Appear(item, p.reduced) for item in self.body()], ft.Container(height=6)]
        footer = navigation(p, self.routes, self.active)
        if p.height < 480 or p.double:
            self.scroll_body.controls.insert(0, self.companion)
            self.frame.controls = [header, self.scroll_body, footer]
        else:
            self.frame.controls = [header, self.companion, self.scroll_body, footer]
        self.frame.spacing = 4 if compact else 8
        self.bounds.padding = ft.padding.symmetric(horizontal=8 if compact else 14, vertical=4)


def navigation(p, r, active):
    compact = p.width < 430 or p.large
    nav = []
    for label, icon, action in (
        ("Home", ft.Icons.HOME_OUTLINED, r.home), ("Trends", ft.Icons.INSIGHTS, r.trends),
        ("New Reading", ft.Icons.ADD, r.new), ("History", ft.Icons.HISTORY, r.history),
        ("Profile", ft.Icons.PERSON_OUTLINE, r.profile),
    ):
        selected = label == active
        new = label == "New Reading"
        ink = ACCENT if selected else TEXT_SECONDARY
        nav.append(ft.TextButton(
            content=ft.Column([
                ft.Container(ft.Icon(icon, size=25 if new else 22,
                                     color=ft.Colors.ON_PRIMARY if new else ink),
                             alignment=ft.alignment.center, width=44, height=42 if new else 34,
                             border_radius=22, bgcolor=ACCENT if new else ACCENT_SOFT if selected else None,
                             animate=0 if p.reduced else FADE),
                ft.Text("New" if new and compact else label, size=12 if compact else 14, color=ink,
                        weight=ft.FontWeight.W_600 if selected else None, text_align=ft.TextAlign.CENTER),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, tight=True),
            expand=True, tooltip="Health patterns" if label == "Trends" else "Health profile" if label == "Profile" else label,
            on_click=lambda _, fn=action: fn(), style=focus_style(p, 14)))
    footer = ft.Container(ft.Row(nav, spacing=0, vertical_alignment=ft.CrossAxisAlignment.START),
                          padding=ft.padding.symmetric(vertical=5), bgcolor=SURFACE,
                          border_radius=18, border=ft.border.all(1, BORDER))
    return footer
