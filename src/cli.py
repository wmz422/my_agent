# from prompt_toolkit import prompt
# from rich.console import Console
# from rich.markdown import Markdown
# from tts import Speaker
# import re


# def speech_text(md: str) -> str:
#     """把回答里不该念的东西去掉。"""
#     md = re.sub(r"```.*?```", "（一段代码，见屏幕）", md, flags=re.S)
#     md = re.sub(r"^\s*\|.*\|\s*$", "", md, flags=re.M)      # 表格行
#     md = re.sub(r"`([^`]*)`", r"\1", md)                    # 行内代码
#     md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)      # 链接/图片
#     return md.strip()

# class Cli:
#     def __init__(self):
#         self._concole=Console()
#     def read_prompt(self,out:str=None)->str:
#         text=prompt(out,multiline=True)
#         print("\n")
#         return text
#     def show_answer(self,answer:str)->str:
#         self._concole.print(Markdown(answer))
#         print("\n")
#         self._concole.print(Markdown("---"))
        

        # sp=Speaker()
        # sp.say(speech_text(answer))
#cli=Cli()
#breakpoint()

from prompt_toolkit import prompt
from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text
from application import input_queue,app,_answer_ansi,out_control,out_window
from threading import Thread
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.layout import Window
from prompt_toolkit.layout.controls import FormattedTextControl
import re
from tts import Speaker


class Cli:
    def __init__(self):
        self.app=app
        self._concole=Console(
            force_terminal=True,       # 保留终端样式
            color_system="truecolor",
        )
        self.input_queue=input_queue


        self._answer_ansi = _answer_ansi
        self.out_control = out_control
        self.out_window = out_window

        def _run_app():
            self.app.run()
            self.input_queue.put(None)#结束标志

        app_thread=Thread(target=_run_app)
        app_thread.start()

    def speech_text(self,md: str) -> str:
        """把回答里不该念的东西去掉。"""
        md = re.sub(r"```.*?```", "（一段代码，见屏幕）", md, flags=re.S)
        md = re.sub(r"^\s*\|.*\|\s*$", "", md, flags=re.M)      # 表格行
        md = re.sub(r"`([^`]*)`", r"\1", md)                    # 行内代码
        md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)      # 链接/图片
        return md.strip()
     
    def read_prompt(self,out:str=None)->str:
        text=input_queue.get()
        if text==None:
            return None
        self.show_user(text)
        return text

    def show_user(self, text: str) -> None:
        self._show_message(
            Text(text, style="#87d7ff"),
            label="你",
            label_style="bold #87d7ff",
        )

    def show_answer(self,answer:str,append=True)->None:
        self._show_message(
            Markdown(answer),
            label="助手",
            label_style="bold #87d7af",
            append=append,
        )

        sp=Speaker()
        sp.say(self.speech_text(answer))

    def _show_message(self, content, label: str, label_style: str, append=True) -> None:
        info = self.out_window.render_info
        width = info.window_width if info else 80
        with self._concole.capture() as capture:
            self._concole.print(
                Text(f"── {label} ──", style=label_style),
                width=max(1, width),
            )
            self._concole.print(
                content,
                width=max(1, width),
            )
        rendered = capture.get()
        def update_ui():
            if not self.app.is_running:
                return
            if append:
                self._answer_ansi += rendered + "\n"
            else:
                self._answer_ansi = rendered
            self.out_control.set_ansi(self._answer_ansi)
            self.app.invalidate()

        # Buffer and layout updates belong to the application's event-loop thread.
        loop = self.app.loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(update_ui)
        
