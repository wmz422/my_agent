from prompt_toolkit import prompt
from rich.console import Console
from rich.markdown import Markdown
from tts import Speaker
import re


def speech_text(md: str) -> str:
    """把回答里不该念的东西去掉。"""
    md = re.sub(r"```.*?```", "（一段代码，见屏幕）", md, flags=re.S)
    md = re.sub(r"^\s*\|.*\|\s*$", "", md, flags=re.M)      # 表格行
    md = re.sub(r"`([^`]*)`", r"\1", md)                    # 行内代码
    md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)      # 链接/图片
    return md.strip()

class Cli:
    def __init__(self):
        self._concole=Console()
    def read_prompt(self,out:str=None)->str:
        text=prompt(out,multiline=True)
        print("\n")
        return text
    def show_answer(self,answer:str)->str:
        self._concole.print(Markdown(answer))
        print("\n")
        self._concole.print(Markdown("---"))
        #breakpoint()
        sp=Speaker()
        sp.say(speech_text(answer))
#cli=Cli()
#breakpoint()