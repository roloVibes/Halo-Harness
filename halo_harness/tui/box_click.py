"""halo_harness.tui.box_click -- a press on the typing box's frame gives it the keys (3.6.0.36 point 5).

The owner: "to initiate the blinky text to type again i have to literally click exacly at the left corner of the tui
- can typing be enabled when any part of the text box bring back the blinking typing ability?"

A press on the box's own rows is the box's (`PromptInput._on_mouse_down`: the cursor goes where the text is, or to
its end). A press on the frame around it -- the line above it (`#prompt-row`'s top border) and the prompt sign left
of it -- lands on widgets that cannot take the focus, so Textual did nothing. Here such a press gives the box the
keys and the blinking cursor at the end of the text, through `_focus_on_base` (a shown card is made to wait, as Tab
does). Only while the base screen shows. Not the wait line (its click turns to the card) and not the status bar.
"""

from __future__ import annotations

FRAME_IDS = ("prompt-row", "prompt-glyph")


def after_press(app, event) -> None:
    from textual import events
    if not isinstance(event, events.MouseDown) or not app.screen_stack or app.screen is not app.screen_stack[0]:
        return
    try:
        widget, _region = app.screen.get_widget_at(*event.screen_offset)
    except Exception:
        return
    if getattr(widget, "id", None) not in FRAME_IDS:
        return
    from textual.widgets.text_area import Selection
    box = app.prompt_input
    app._focus_on_base(box)
    box.selection = Selection.cursor(box.document.end)
