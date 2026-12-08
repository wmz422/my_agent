from prompt_toolkit import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.layout.containers import HSplit, Window
from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.widgets import Frame
from prompt_toolkit.layout.dimension import Dimension
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.layout import Window
from prompt_toolkit.layout.controls import FormattedTextControl
import queue

input_queue=queue.Queue()

bindings=KeyBindings()

@bindings.add("c-c")#注册这个
def _(event):
    """ Exit when `c-c` is pressed. """
    event.app.exit()

@bindings.add("c-j")
def _(event):
    event.current_buffer.insert_text("\n")

def submit(buffer)->bool:
    if input_queue.empty():
        input_queue.put(buffer.text.strip())
        return False
    else:
        return True

input_buffer = Buffer(
    multiline=False,
    accept_handler=submit,
)  # Editable buffer.
input_control=BufferControl(
    buffer=input_buffer,

    # input_processor=[
    #     BeforeInput(">"),#这里可以有sytle
    # ]
)
input_window=Window(
    content=input_control,
    height=Dimension(min=1, max=5),
    wrap_lines=True,
    dont_extend_height=True,
    style="#ff0000"
)

_answer_ansi = ""

out_control = FormattedTextControl(
    text=lambda: ANSI(_answer_ansi),
    focusable=False,
    show_cursor=False,
)

out_window = Window(
    content=out_control,
    wrap_lines=True,
)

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

app = Application(layout=layout, full_screen=True,key_bindings=bindings)
