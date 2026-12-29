"""Paged timeline with scoped detail, revision and confirmation views."""
from threading import Lock
from datetime import datetime

import flet as ft
from sqlalchemy.exc import SQLAlchemyError

from pressora.agent.data_models import MeasurementMetric, needs_entry_check
from pressora.services.history import History, LIMIT, ZONE
from pressora.services.measurements import MeasurementService
from pressora.ui.expressions import Interaction
from pressora.ui.theme import ACCENT, ERROR, TEXT_SECONDARY, create_text_field
from pressora.ui.visual import Review, button, card, column, target_text


def stamp(dt):
    return dt.astimezone(ZONE).strftime("%d %b %Y · %H:%M:%S")


def numbers(values):
    a,b,c = values
    return f"{a}/{b} mmHg · {c} bpm"


def comparisons(p,saved):
    if not saved:
        return [p.text("No historical target comparison available.",14)]
    lines = []
    for m in MeasurementMetric:
        item = saved.result.evaluation_for(m)
        t = item.target
        lines.append(p.text(f"{m.label} · {item.status.value.replace('_',' ').lower()} · "
                            +target_text(t.minimum,t.maximum,m.unit),14))
    return lines


def timeline(app,user,filters=None):
    p = app.prefs
    service = History(app.database,user.user_id)
    period,first,last,oldest,offset = filters or ("All","","",False,0)
    period_field = ft.Dropdown(label="Period",value=period,options=[ft.dropdown.Option(v)
                            for v in ("All","7 days","30 days","90 days","One date","Custom")])
    start = create_text_field("Start or specific date",value=first,hint_text="YYYY-MM-DD")
    end = create_text_field("End date",value=last,hint_text="YYYY-MM-DD")
    order = ft.Checkbox(label="Oldest first",value=oldest)
    lock = Lock()
    content = []
    view = Review(p,app.routes,"History","Loading your readings.",lambda:content,"History")

    def active():
        return app._switcher.content is view and app.authenticated_session.current_user == user

    def show(title,message,items,event=Interaction.HISTORY):
        if not active():
            return
        content[:] = items
        view.title,view.message = title,message
        view.robot.react(event)
        view.resize()
        app.page.update()
        if view.scroll_body.page:
            view.scroll_body.scroll_to(offset=0,duration=0)

    def back():
        return button(p,"Back to history",lambda:load(offset),ft.Icons.ARROW_BACK)

    def process(fn):
        if not active() or not lock.acquire(False):
            return
        try:
            show("History","Updating your readings.",[ft.ProgressBar()],Interaction.PROCESS)
            fn()
        except (ValueError,LookupError,TypeError,PermissionError,SQLAlchemyError,RuntimeError,ArithmeticError):
            show("History","Could not finish. Reopen the reading and try again.",[back()],Interaction.ERROR)
        finally:
            lock.release()

    def record(e):
        mid = e.original.measurement_id
        label = numbers(e.values)
        if any(needs_entry_check(v) for v in e.values):
            label += " · Check recorded digits"
        status = {"active":"Corrected" if e.number else "Recorded",
                  "excluded":"Excluded from analysis","non_event":"Not a measurement event"}[e.state]
        if e.original.consistency_flag and not e.number:
            status = "Excluded · check original values"
        if e.evaluated:
            status += "\n" + "\n".join(
                m.label + " - " + e.evaluated.result.evaluation_for(m).status.value.replace("_"," ").lower()
                for m in MeasurementMetric)
        confirm = column([])
        confirm.visible = False

        def remove():
            if not confirm.visible:
                return
            def erase():
                MeasurementService(app.database,user.user_id).delete_reading(
                    patient,mid,e.original.measured_at,expected=e.number)
                if active():
                    timeline(app,user,(period,first,last,oldest,offset))
            process(erase)

        def toggle(_=None):
            confirm.visible = not confirm.visible
            app.page.update()

        confirm.controls = [p.text("Permanently delete this reading, revisions and linked evidence? "
                                   "This cannot be undone. Use exclusion to keep the record."),
                            button(p,"Cancel",toggle),button(p,"Delete",remove)]
        return card(ft.Row([p.text(stamp(e.original.measured_at),14,TEXT_SECONDARY,expand=True),
                            ft.IconButton(ft.Icons.DELETE_OUTLINE,icon_color=ERROR,tooltip="Delete reading",
                                          on_click=toggle,width=48,height=48)]),
                    p.text(label,18,bold=True),p.text(status,14),
                    p.text("At recording · "+(e.summary or "No saved observations"),14,TEXT_SECONDARY),
                    button(p,"Reading details",lambda:process(lambda:detail(mid)),ft.Icons.OPEN_IN_NEW),
                    confirm)

    def change(e,action,values=None):
        mid = e.original.measurement_id
        def apply():
            service.change(mid,e.number,action,values,confirmed=True)
            detail(mid,True)
        process(apply)

    def correct(e):
        fields = [create_text_field(m.label+" ("+m.unit+")",value=str(v),keyboard_type=ft.KeyboardType.NUMBER)
                  for m,v in zip(MeasurementMetric,e.values)]
        issue = p.text("",14,ERROR)
        def review():
            from pressora.agent.data_models import MeasurementInput
            from pressora.agent.perception import validate_measurement_input
            values = [f.value for f in fields]
            check = validate_measurement_input(MeasurementInput(*values))
            if not check.is_valid:
                issue.value = check.message
                view.robot.react(Interaction.CORRECT)
                app.page.update()
                return
            show("Confirm correction","Check all three numbers against your device.",[
                card(p.text(stamp(e.original.measured_at)),p.text("Before · "+numbers(e.values)),
                     p.text("After · "+numbers(values),bold=True),
                     p.text("The original stays in revision history. Current analysis will be refreshed."),
                     button(p,"Save correction",lambda:change(e,"correct",values),primary=True),
                     button(p,"Back",form),back())],Interaction.CLARIFY)

        def form():
            show("Correct reading","The original time and target context will stay the same.",[
                card(p.text(stamp(e.original.measured_at)),*fields,issue,
                     button(p,"Review correction",review,primary=True),back())],Interaction.QUESTION)
        form()

    def exclude(e,action):
        message = {"excluded":"Keep this event for schedule matching but remove its values from analysis.",
                   "non_event":"This event did not happen. Remove it from analysis and schedule matching.",
                   "restore":"Restore this event for schedule matching and recheck analytical eligibility."}[action]
        show("Confirm change",message,[card(p.text(stamp(e.original.measured_at)),p.text(numbers(e.values)),
             p.text("Earlier evidence is preserved. You can reverse this change."),
             button(p,"Confirm change",lambda:change(e,action),primary=True),back())],Interaction.CLARIFY)

    def detail(mid,success=False):
        e,revisions,traces = service.detail(mid)
        items = [card(p.text(stamp(e.original.measured_at)),p.text(numbers(e.values),20,bold=True),
                      p.text(f"Revision {e.number} · "+e.state.replace("_"," ")),
                      *comparisons(p,e.evaluated))]
        if e.state == "active":
            items += [button(p,"Correct reading",lambda:correct(e),ft.Icons.EDIT,True),
                      button(p,"Exclude from analysis",lambda:exclude(e,"excluded"))]
        else:
            items.append(button(p,"Restore event",lambda:exclude(e,"restore")))
        if e.state != "non_event":
            items.append(button(p,"Event did not happen",lambda:exclude(e,"non_event")))
        items.append(card(p.text("Original reading and targets",bold=True),
                          p.text(numbers([e.original.systolic,e.original.diastolic,e.original.heart_rate])),
                          *comparisons(p,e.saved)))
        if revisions:
            items.append(card(p.text("Revision history",bold=True),*[p.text(
                f"#{r.number} replaces #{r.supersedes} · {stamp(r.changed_at)} · {r.action.replace('_',' ')}\n"
                +numbers(r.before)+" → "+numbers(r.values_after),14) for r in revisions]))
        for i,(trace,stale) in enumerate(traces):
            title = "Recalculated" if i or revisions and not stale else "Recorded findings"
            lines = [p.text(trace.decision.message),*[p.text(v,14) for v in trace.decision.secondary]]
            for f in trace.initial:
                if f.key == "forest":
                    lines.append(p.text("Personal comparison · "+f.value,14))
                elif f.key == "outlier":
                    lines.append(p.text("Statistical difference from earlier readings.",14))
                elif f.key.startswith(("trend.","variability.","SMA.")):
                    lines.append(p.text(str(f.value),14))
            items.append(ft.ExpansionTile(title=p.text(title+(" · superseded" if stale else ""),16,bold=True),
                         subtitle=p.text(stamp(datetime.fromisoformat(trace.timestamp)),14),controls=lines))
        if not traces:
            items.append(p.text("Historical reasoning and personal comparison unavailable."))
        show("Reading details","Changes saved. Analysis refreshed." if success else
             "Historical comparisons use the targets recorded at that time.",[*items,back()],
             Interaction.COMPLETE if success else Interaction.HISTORY)

    def load(index=0):
        nonlocal offset,period,first,last,oldest,patient
        if not active():
            return
        try:
            from pressora.services.history import owner
            with app.database.session_scope() as db:
                patient = owner(db,user.user_id).id
            rows,more = service.page(period_field.value,start.value,end.value,order.value,index)
            offset,period,first,last,oldest = index,period_field.value,start.value,end.value,order.value
        except (ValueError,OverflowError):
            show("History","Use YYYY-MM-DD and check the date order.",[filter_card()],Interaction.CORRECT)
            return
        except (SQLAlchemyError,LookupError,PermissionError,RuntimeError,TypeError):
            show("History","Could not load readings.",[button(p,"Retry",lambda:load(index))],Interaction.ERROR)
            return
        items = [filter_card(),*[record(e) for e in rows]]
        if not rows:
            items.append(p.text("No measurements in this period."))
        if offset:
            items.append(button(p,"Previous page",lambda:load(max(0,index-LIMIT))))
        if more:
            items.append(button(p,"Next page",lambda:load(index+LIMIT)))
        show("History",f"{period} · Page {1+index//LIMIT} · Asia/Amman",items)

    def filter_card():
        return ft.ExpansionTile(title=p.text("Dates and order",bold=True),
            controls=[card(period_field,start,end,order,button(p,"Apply filters",lambda:load(),primary=True))])

    patient = None
    app._show(view)
    load()

