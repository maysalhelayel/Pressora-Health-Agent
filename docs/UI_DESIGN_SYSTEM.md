# UI Design System

## Phase 05A scope

Pressora uses native Python and Flet controls. One animated companion remains
on home during entry, deferral and saved results. Only the dialogue and
interaction content change. No medical state is inferred from expressions.

## Visual tokens

| Token | Value | Use |
| --- | --- | --- |
| Background | `#F2F7FA` | Page background |
| Surface | `#FFFFFF` | Cards and text fields |
| Primary text | `#183247` | Headings and key content |
| Secondary text | `#597183` | Supporting text |
| Accent | `#147D83` | Primary actions and brand elements |
| Soft accent | `#E5F4F2` | Informational callouts |
| Border | `#DCE7EC` | Cards and field outlines |
| Error | `#A93232` | Inline validation feedback |

Shared tokens and small component factories live in `pressora/ui/theme.py`.
Cards, rounded fields, consistent button height, and responsive rows are used
to keep the current screens visually consistent.

## Layout and interaction

- Login and registration are centered responsive panels.
- Onboarding shows a four-step progress indicator; the schedule step supports
  adding/removing local times.
- Home and profile routes are protected by the application controller.
- Profile data is read-only in this phase.
- Screen changes use a 240 ms Flet fade transition.
- Error messages are shown inline. No credentials or patient details are
  written to application logs.
- The page can scroll vertically on constrained viewports.

These design choices are implementation details, not a claim of formal
accessibility certification. Keyboard and assistive-technology usability
should receive dedicated review before a production release.

## Companion and interactions

The shared character uses a Flet Stack of rounded gradient shells, a digital
visor, two luminous eyes, a smile, antenna, arms and a heart badge. The same
geometry scales at resize. An asynchronous task starts on mount, gently
changes the body offset and periodically scales the eyes closed and open.
Unmount cancels the task. The motion button stops idle movement and blinking
and shortens panel and pose transitions for this client. Key feedback and
global route fades remain enabled.

| Expression | Trigger |
| --- | --- |
| GREETING | Initial systolic prompt |
| ASKING | Diastolic prompt |
| ENCOURAGING | Heart-rate prompt |
| LISTENING | Keypad or text field input, with no microphone |
| CONCERNED | Input validation error |
| THINKING | Save request in progress |
| SERIOUS | Save could not complete |
| HAPPY | Successful save regardless of target status |
| IDLE | Cancel, first-step Back or Not now |

InteractionPanel accepts existing controls, messages, a progress ring and
optional choice buttons. Choice and yes/no helpers have no decision policy.
The compact toolbar exposes motion, patterns, profile and sign-out actions.
Leaving home discards the local draft. Returning from another screen starts
a fresh optional entry. Deferral never modifies schedule history or adherence.
The regular retrospective rules still apply to closed schedule windows.

## Rendered synthetic examples

[Desktop](phase05a/desktop.png) ? [Mobile](phase05a/mobile.png) ?
[Systolic](phase05a/systolic.png) ? [Diastolic](phase05a/diastolic.png) ?
[Heart rate](phase05a/pulse.png) ? [Result](phase05a/result.png) ?
[Deferred](phase05a/deferred.png)


## Phase 13 final UI and interactive robot

The final shared tokens, two themes, three review text scales, focus indicators, animation lifecycle, responsive breakpoints and evidence are indexed in the [design system](phase13/design_system.md) and [expression inventory](phase13/expression_inventory.md). See the [Phase 13 study](PHASE_13_STUDY.md).
