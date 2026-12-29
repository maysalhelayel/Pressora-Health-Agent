"""Independent, volatile ECG review. No agent actions or clinical decisions."""
import asyncio
from pathlib import Path
from threading import RLock
from urllib.parse import urlsplit

import flet as ft

from pressora.ecg import uploads
from pressora.ecg.classifier import classifier
from pressora.ecg.images import MAX_BYTES, validate
from pressora.ui.visual import Review, button, card, heading


class ECGScreen(Review):
    def __init__(self, app, owner):
        self.app, self.owner = app, owner
        self.guard = RLock()
        self.generation = 0
        self.selected = self.result = self.upload_key = None
        self.busy = self.closed = False
        self.error = ""
        self.picker = ft.FilePicker(on_result=self.picked,on_upload=self.upload_status)
        app.page.overlay.append(self.picker)
        super().__init__(app.prefs,app.routes,"ECG images","Research only. Classify a saved ECG image locally.",
                         self.build_cards,"Profile")

    def active_view(self):
        return (not self.closed and self.app._switcher.content is self
                and self.app.authenticated_session.current_user == self.owner)

    def draw(self):
        if self.active_view():
            self.resize()
            self.app.page.update()
            if self.scroll_body.page:
                self.scroll_body.scroll_to(offset=0,duration=0)

    def reset(self):
        with self.guard:
            self.generation += 1
            uploads.take(self.upload_key)
            self.upload_key = self.selected = self.result = None
            self.busy = False
            self.error = ""
            self.draw()

    def clear_ecg(self):
        with self.guard:
            self.closed = True
            self.reset()
            self.scroll_body.controls.clear()
            if self.picker in self.app.page.overlay:
                self.app.page.overlay.remove(self.picker)

    def choose(self):
        if self.active_view() and not self.busy:
            self.picker.pick_files(dialog_title="Select ECG image",file_type=ft.FilePickerFileType.CUSTOM,
                                   allowed_extensions=["jpg","jpeg","png"])

    def upload_status(self, event):
        if event.error and self.active_view():
            self.error = "Could not open the image. Try the local desktop app."
            self.draw()

    def picked(self, event):
        if not event.files or not self.active_view() or self.busy:
            return
        file = event.files[0]
        self.reset()
        version = self.generation
        try:
            if not 0 < file.size <= MAX_BYTES:
                raise ValueError
            if getattr(self.app.page,"web",False):
                url = urlsplit(self.app.page.url)
                if url.hostname not in ("localhost","127.0.0.1"):
                    raise ValueError
                scheme = "https" if url.scheme in ("wss", "https") else "http"
                self.upload_key = uploads.register(lambda data:self.receive(file.name,data,version))
                self.picker.upload([ft.FilePickerUploadFile(file.name,
                    f"{scheme}://{url.netloc}/image/{self.upload_key}",id=file.id)])
            else:
                path = Path(file.path)
                if not path.is_file():
                    raise ValueError
                with path.open("rb") as handle:
                    self.receive(file.name,handle.read(MAX_BYTES+1),version)
        except (OSError,TypeError,ValueError):
            self.error = "Select a local JPEG or PNG between 1 byte and 8 MiB."
            self.draw()

    def receive(self, name, data, version):
        try:
            image = validate(name,data)
        except (OSError,ValueError):
            image = None
        with self.guard:
            if version != self.generation or not self.active_view():
                return
            self.selected = image
            self.error = "" if image else "Cannot read this image. Try a JPEG or PNG up to 8 MiB and 12 megapixels."
            self.draw()

    def analyze(self):
        with self.guard:
            if not self.active_view() or not self.selected or self.busy or self.result:
                return
            self.busy, self.error = True, ""
            self.draw()
            self.app.page.run_task(self.run_prediction,self.generation,self.selected)

    async def run_prediction(self, version, image):
        try:
            result = await asyncio.to_thread(classifier.predict,image)
        except Exception:
            result = None
        with self.guard:
            if version != self.generation or not self.active_view():
                return
            self.result, self.busy = result, False
            if result is not None:
                self.selected = None
            if result is None:
                self.error = "Analysis failed. Check the local ECG runtime and model, then retry."
            self.draw()

    def build_cards(self):
        p = self.prefs
        cards = []
        if self.error:
            cards.append(card(p.text(self.error,bold=True)))
        if self.busy:
            cards.append(card(p.text("Analyzing locally…",bold=True),ft.ProgressBar(),
                              button(p,"Cancel",self.reset)))
        elif self.result:
            r = self.result
            cards.append(card(p.text("Model classification",15),
                              p.text(r.label,25,bold=True),
                              p.text("Experimental image label only. This cannot diagnose or rule out a condition.",15),
                              button(p,"Analyze another image" if not p.double else "New image",self.reset,ft.Icons.RESTART_ALT,True),
                              ft.ExpansionTile(title=p.text("Model details",16,bold=True),controls=[
                                  p.text(r.model,14),p.text(f"Uncalibrated score: {r.score:.6f}",14),
                                  p.text("Above 0.5 maps to Abnormal. Otherwise Normal.",14),
                                  p.text(f"Processing: {r.total_ms/1000:.2f} s",14)])))
        if self.selected and not self.result:
            controls = [ft.Image(src_base64=self.selected.preview,height=145,fit=ft.ImageFit.CONTAIN,
                                 semantics_label="Selected image preview"),
                        p.text(self.selected.name,14,max_lines=2,overflow=ft.TextOverflow.ELLIPSIS)]
            if not self.busy and not self.result:
                controls.extend([button(p,"Analyze ECG",self.analyze,ft.Icons.QUERY_STATS,True),
                                 button(p,"Replace image",self.choose),button(p,"Remove image",self.reset)])
            cards.append(card(*controls))
        elif not self.result:
            cards.append(card(heading(p,ft.Icons.IMAGE_OUTLINED,"Choose an ECG image"),
                              p.text("JPEG or PNG · 8 MiB maximum · 12 megapixels",15),
                              button(p,"Select Image",self.choose,ft.Icons.ADD_PHOTO_ALTERNATE_OUTLINED,True),
                              p.text("Images and results stay out of your health history and reports.",14)))
        cards.append(card(heading(p,ft.Icons.INFO_OUTLINE,"Research limits"),
                          p.text("This model classifies images, not live signals. It cannot verify that the image is an ECG. "
                                 "Unrelated images, poor quality or unfamiliar layouts can give unreliable results.",15),
                          p.text("No clinical validation. Neither label is a diagnosis or a safety assessment.",15)))
        return cards

