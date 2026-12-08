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
from application import input_queue,app,_answer_ansi,out_control,out_window
from threading import Thread
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.layout import Window
from prompt_toolkit.layout.controls import FormattedTextControl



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

        self.out_control.text = lambda: ANSI(self._answer_ansi)
        app_thread=Thread(target=app.run)
        app_thread.start()
    def read_prompt(self,out:str=None)->str:
        text=input_queue.get()
        return text
    def show_answer(self,answer:str,append=False)->str:
        info = self.out_window.render_info
        width = info.window_width if info else 80
        with self._concole.capture() as capture:
            self._concole.print(
                Markdown(answer),
                width=max(1, width),
            )
        rendered = capture.get()
        if append:
            self._answer_ansi += rendered + "\n"
        else:
            self._answer_ansi = rendered
        self.app.invalidate()
        
