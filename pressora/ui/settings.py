"""Patient controls on the existing responsive Review shell."""
from datetime import time
from threading import Lock

import flet as ft
from sqlalchemy.exc import SQLAlchemyError

from pressora.services.authentication import AuthenticationError
from pressora.services.management import Management
from pressora.services.onboarding import OnboardingService
from pressora.ui.expressions import Interaction
from pressora.ui.onboarding_screens import build_personal_step, build_history_step, build_targets_step
from pressora.ui.theme import ERROR, create_text_field
from pressora.ui.visual import Review, button, card, heading


def edit_section(app,user,section):
    if app.authenticated_session.current_user != user:
        return
    service = Management(app.database,user.user_id)
    state = OnboardingService(app.database,user.user_id).get_state()

    def save(*args):
        if app.authenticated_session.current_user != user or app._switcher.content is not form:
            return
        try:
            values = args[:-1]
            if section == "personal":
                values = (int(values[0]),values[1])
            elif section == "targets":
                values = values[0]
            service.profile(section,values)
        except (ValueError,TypeError,SQLAlchemyError,OverflowError,LookupError):
            app._set_error(args[-1],"Check the fields and try saving again.")
            return
        if app.authenticated_session.current_user == user and app._switcher.content is form:
            settings(app,user,"Profile changes saved.")

    if section == "personal":
        form = build_personal_step(state,save,app.logout,app.show_settings)
    else:
        builder = build_history_step if section == "history" else build_targets_step
        form = builder(state,save,app.show_settings,app.logout)
    app._show(form)


def settings(app,user,message="Manage your profile, preferences and privacy."):
    p = app.prefs
    service = Management(app.database,user.user_id)
    lock = Lock()
    page = app.page
    view = Review(p,app.routes,"Settings",message,lambda:[],"Profile")

    def active():
        return app.authenticated_session.current_user == user and app._switcher.content is view

    def render(title,body,notice,event=Interaction.HISTORY):
        if not active():
            return
        view.title,view.body,view.message = title,body,notice
        view.robot.react(event)
        view.resize()
        page.update()
        if view.scroll_body.page:
            view.scroll_body.scroll_to(offset=0,duration=0)

    def perform(work,success):
        if not active() or not lock.acquire(False):
            return
        try:
            view.message = "Updating your account."
            view.robot.react(Interaction.PROCESS)
            view.resize()
            page.update()
            work()
            if active():
                success()
        except (AuthenticationError,ValueError,TypeError,OverflowError,LookupError,SQLAlchemyError,RuntimeError) as exc:
            if active():
                view.robot.react(Interaction.CORRECT)
                view.message = str(exc) if isinstance(exc,AuthenticationError) else "Check the entries and try again."
                view.resize()
                page.update()
        finally:
            lock.release()

    def back():
        return button(p,"Back to settings",app.show_settings,ft.Icons.ARROW_BACK)

    def account(deleting):
        current = create_text_field("Current password",password=True)
        new = create_text_field("New password",password=True,hint_text="At least 12 characters")
        repeat = create_text_field("Confirm new password",password=True)
        confirm = ft.Checkbox(label="I understand deletion is permanent.",value=False)

        def submit():
            def work():
                try:
                    if deleting:
                        service.delete_account(current.value,confirmed=confirm.value)
                    else:
                        service.password(current.value,new.value,repeat.value)
                finally:
                    current.value = new.value = repeat.value = ""
            if deleting and not confirm.value:
                render("Delete account",body,"Read and confirm the consequences first.",Interaction.CLARIFY)
                return
            perform(work,lambda:app.end_account_sessions(user,
                "Account and local records deleted." if deleting else "Password changed. Sign in again."))

        def body():
            if deleting:
                return [card(p.text("This cannot be undone.",bold=True,color=ERROR),
                       p.text("Your local account, profile, readings, revisions, analyses, check-ins, schedules, "
                              "reminder history and patient preferences will be removed."),
                       p.text("Exported PDFs, backups and device preferences may remain. This is not secure file erasure."),
                       current,confirm,button(p,"Permanently delete account",submit,ft.Icons.DELETE_FOREVER),
                       button(p,"Cancel",app.show_settings,primary=True))]
            return [card(current,new,repeat,button(p,"Update password",submit,primary=True),back())]
        render("Delete account" if deleting else "Change password",body,
               "Confirm your password for "+user.username+". This action signs you out.")

    def schedule():
        state = OnboardingService(app.database,user.user_id).get_state()
        slots = []
        def add(value="",active=True):
            field = create_text_field("Daily time (HH:MM)",value=value,hint_text="08:30")
            enabled = ft.Switch(label="Enabled",value=active)
            slots.append((field,enabled))

        for slot in state.memory.schedules:
            add(slot.scheduled_time.strftime("%H:%M"),slot.enabled)

        def update(slot=None):
            if slot is None:
                add()
            elif slot in slots:
                slots.remove(slot)
            view.resize()
            page.update()

        def commit():
            changes = []
            for field,on in slots:
                value = (field.value or "").strip()
                t = time.fromisoformat(value)
                if value != t.strftime("%H:%M"):
                    raise ValueError("Use HH:MM.")
                changes.append((t,on.value))
            service.schedule(changes)

        def body():
            entries = [card(field,on,button(p,"Remove time",lambda pair=(field,on):update(pair),
                                             ft.Icons.REMOVE_CIRCLE_OUTLINE)) for field,on in slots]
            return [p.text("Use unique 24-hour times in Asia/Amman. Disable all times to pause. "
                           "Earlier scheduled opportunities are preserved.",15),*entries,
                    button(p,"Add time",update,ft.Icons.ADD),
                    button(p,"Save schedule",lambda:perform(commit,lambda:settings(app,user,"Schedule saved.")),primary=True),
                    back()]
        render("Measurement schedule",body,"Changes apply from the time you save.")

    def body():
        return [
            card(heading(p,ft.Icons.PERSON_OUTLINE,"Profile · "+user.username),
                 button(p,"Personal information",lambda:edit_section(app,user,"personal")),
                 button(p,"Conditions and medications",lambda:edit_section(app,user,"history")),
                 button(p,"Physician-defined targets",lambda:edit_section(app,user,"targets")),
                 button(p,"Measurement schedule",schedule)),
            card(heading(p,ft.Icons.PALETTE_OUTLINED,"Appearance and accessibility"),
                 p.text("Saved on this device.",14),
                 button(p,"Light mode" if p.dark else "Dark mode",lambda:view.toggle("dark")),
                 button(p,f"Text size · {int(p.scale*100)}%",lambda:view.toggle("large")),
                 button(p,"Enable motion" if p.reduced else "Reduce motion",lambda:view.toggle("reduced"))),
            card(heading(p,ft.Icons.NOTIFICATIONS_OUTLINED,"Interactions"),
                 invitations,reminders,p.text("These choices apply to your account. Reminders only appear "
                 "while Pressora is active. Schedule tracking continues.",14),
                 button(p,"Save preferences",lambda:perform(lambda:service.options(invitations.value,reminders.value),
                        lambda:settings(app,user,"Preferences saved.")),primary=True)),
            card(heading(p,ft.Icons.LOCK_OUTLINE,"Account"),
                 button(p,"Change password",lambda:account(False)),
                 button(p,"Sign out",app.logout),button(p,"Delete account",lambda:account(True))),
            card(heading(p,ft.Icons.PRIVACY_TIP_OUTLINED,"Privacy and data"),
                 p.text("The local database and exported PDFs are unencrypted. Protect access to this device. "
                 "Choose what to share before exporting a report. Previously saved copies remain outside the app."),
                 p.text("In History, correct values while keeping originals or exclude them from analysis. "
                        "Mark an event that did not happen to remove it from schedule matching too."),
                 button(p,"Open history",app.routes.history)),button(p,"Back to profile",app.show_profile)]

    app._show(view)
    try:
        invite,remind = service.preferences()
    except (SQLAlchemyError,LookupError,PermissionError):
        render("Settings",lambda:[back()],"Cannot load preferences. Try again.",Interaction.ERROR)
        return
    invitations = ft.Checkbox(label="Automatic check-in invitations",value=invite)
    reminders = ft.Checkbox(label="In-app measurement reminders",value=remind)
    render("Settings",body,message,Interaction.COMPLETE if message.endswith("saved.") else Interaction.HISTORY)

