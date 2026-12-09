"""Read-only answer viewer with ANSI styles and normal buffer navigation."""

from prompt_toolkit.buffer import Buffer
from prompt_toolkit.application import get_app
from prompt_toolkit.document import Document
from prompt_toolkit.formatted_text import ANSI, fragment_list_to_text, to_formatted_text
from prompt_toolkit.formatted_text.utils import split_lines
from prompt_toolkit.layout.controls import BufferControl
from prompt_toolkit.layout.containers import Window
from prompt_toolkit.lexers import Lexer


class AnsiLexer(Lexer):
    def __init__(self, fragments):
        self.lines = list(split_lines(fragments))

    def lex_document(self, document):
        lines = self.lines
        return lambda lineno: lines[lineno] if lineno < len(lines) else []


class AnswerControl(BufferControl):
    def __init__(self):
        super().__init__(
            buffer=Buffer(read_only=True),
            focusable=True,
            focus_on_click=True,
        )

    def create_content(self, width, height, preview_search=False):
        content = super().create_content(width, height, preview_search)
        get_line = content.get_line

        def get_display_line(row):
            # BufferControl adds a separate unstyled space for the insertion
            # cursor. This read-only viewer hides that cursor: keeping the
            # extra cell would wrap Rich's full-width backgrounds onto a blank
            # second row. Preserve all actual text/padding from the lexer.
            fragments = get_line(row)
            return fragments[:-1]

        content.get_line = get_display_line
        content.show_cursor = False
        return content

    def set_ansi(self, text):
        """Update on the UI thread, preserving the reader's current position."""
        fragments = to_formatted_text(ANSI(text))
        plain_text = fragment_list_to_text(fragments)
        # A new lexer also invalidates cached highlighting if only styles change.
        self.lexer = AnsiLexer(fragments)
        self.buffer.set_document(
            Document(
                plain_text,
                cursor_position=min(self.buffer.cursor_position, len(plain_text)),
            ),
            bypass_readonly=True,
        )


class AnswerWindow(Window):
    """Scroll a read-only transcript by screen rows, independently of its cursor."""

    def __init__(self, **kwargs):
        super().__init__(always_hide_cursor=True, **kwargs)
        self._view_row = 0
        self._max_view_row = 0
        self._follow_tail = True

    def scroll_by(self, rows):
        get_app().layout.focus(self.content)
        self._view_row = max(0, min(self._max_view_row, self._view_row + rows))
        self._follow_tail = self._view_row == self._max_view_row

    def scroll_to_end(self):
        self.scroll_by(self._max_view_row)

    def scroll_to_start(self):
        self.scroll_by(-self._max_view_row)

    def _scroll_down(self):
        self.scroll_by(3)

    def _scroll_up(self):
        self.scroll_by(-3)

    def _scroll(self, ui_content, width, height):
        # Window's default scrolling keeps a text cursor visible. A transcript
        # instead needs a stable viewport, including within a wrapped paragraph.
        if width <= 0 or height <= 0:
            return
        heights = [
            ui_content.get_height_for_line(row, width, self.get_line_prefix)
            for row in range(ui_content.line_count)
        ]
        self._max_view_row = max(0, sum(heights) - height)
        if self._follow_tail:
            self._view_row = self._max_view_row
        else:
            self._view_row = min(self._view_row, self._max_view_row)

        remaining = self._view_row
        self.horizontal_scroll = 0
        for row, line_height in enumerate(heights):
            if remaining < line_height:
                self.vertical_scroll = row
                self.vertical_scroll_2 = remaining
                break
            remaining -= line_height
