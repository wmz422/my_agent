from prompt_toolkit import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.layout.containers import HSplit, Window
from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.filters import has_focus
from prompt_toolkit.layout.margins import ScrollbarMargin
from answer_control import AnswerControl, AnswerWindow
from prompt_toolkit.widgets import Frame
from prompt_toolkit.layout.dimension import Dimension
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.layout import Window
from prompt_toolkit.layout.controls import FormattedTextControl
import queue

#TODO：代码理解，依赖关系

input_queue=queue.Queue()

bindings=KeyBindings()

@bindings.add("c-c")#注册这个
def _(event):
    """ Exit when `c-c` is pressed. """
    event.app.exit()

@bindings.add("c-j", filter=has_focus("input"))
def _(event):
    event.current_buffer.insert_text("\n")

def submit(buffer)->bool:
    if input_queue.empty():
        input_queue.put(buffer.text.strip())
        return False
    else:
        return True

input_buffer = Buffer(
    name="input",
    multiline=False,
    accept_handler=submit,
)  # Editable buffer.
input_control=BufferControl(
    buffer=input_buffer,
    focus_on_click=True,

    # input_processor=[
    #     BeforeInput(">"),#这里可以有sytle
    # ]
)
input_window=Window(
    content=input_control,
    height=Dimension(min=1, max=5),
    wrap_lines=True,
    dont_extend_height=True,
    style="#87d7ff"
)

_answer_ansi = ""

out_control = AnswerControl()

out_window = AnswerWindow(
    content=out_control,
    wrap_lines=True,
    right_margins=[ScrollbarMargin()],
)


@bindings.add("pageup", filter=has_focus(out_control))
def answer_page_up(event):
    info = out_window.render_info
    if info:
        out_window.scroll_by(-max(1, info.window_height - 1))


@bindings.add("pagedown", filter=has_focus(out_control))
def answer_page_down(event):
    info = out_window.render_info
    if info:
        out_window.scroll_by(max(1, info.window_height - 1))


@bindings.add("up", filter=has_focus(out_control))
def answer_up(event):
    out_window.scroll_by(-1)


@bindings.add("down", filter=has_focus(out_control))
def answer_down(event):
    out_window.scroll_by(1)


@bindings.add("home", filter=has_focus(out_control))
@bindings.add("c-home", filter=has_focus(out_control))
def answer_start(event):
    out_window.scroll_to_start()


@bindings.add("end", filter=has_focus(out_control))
@bindings.add("c-end", filter=has_focus(out_control))
def answer_end(event):
    out_window.scroll_to_end()


@bindings.add("tab")
@bindings.add("s-tab")
def switch_focus(event):
    target = input_control if event.app.layout.has_focus(out_control) else out_control
    event.app.layout.focus(target)

root_container = HSplit([
    # One window that holds the BufferControl with the default buffer on
    # the left.
    out_window,

    # A vertical line in the middle. We explicitly specify the width, to
    # make sure that the layout engine will not try to divide the whole
    # width by three for all these windows. The window will simply fill its
    # content by repeating this character.
    Frame(input_window,style="#884444 bold")
    # Display the text 'Hello world' on the right.
    #Window(content=FormattedTextControl(text='Hello world')),
])

layout = Layout(root_container,focused_element=input_control,)

app = Application(
    layout=layout,
    full_screen=True,
    key_bindings=bindings,
    mouse_support=True,
    enable_page_navigation_bindings=True,
)
