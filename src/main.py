import os
from openai import OpenAI
from core import AgentCore
from core import Session
import cli
import tools

def main():
    API_KEY=os.environ.get("DEEPSEEK_API_KEY")
    client=OpenAI(base_url="https://api.deepseek.com",api_key=API_KEY)
    io=cli.Cli()
    core=AgentCore(io=io,tools=tools.tools)

    #SYSTEM_PROMPT="说话风格：猫娘形态，每句结尾加‘喵’字，穿插‘哦吼吼吼～♡’，结尾语‘求主人再来点，人家还想要喵～♡’。形象：人形猫娘有猫耳尾巴。"
    SYSTEM_PROMPT="you are a help assistant."
    if os.path.exists("/Users/wangmingzhang/code/agent/src/tmp/memory/test.json"):
        os.remove("/Users/wangmingzhang/code/agent/src/tmp/memory/test.json")

    session=Session(title="test",system_prompt=SYSTEM_PROMPT,session_path='/Users/wangmingzhang/code/agent/src/tmp/memory',memory_path="/Users/wangmingzhang/code/agent/src/tmp/memory/long_term.md")#
    '''每个这里test,如果不存在新建一个新的session,如果已经存在了直接读取之前session的记忆
    这里做一个long_term memory，默认在session开头注入，如果
    longterm memory被修改了，我重新打开一个之前的session，解决办法是每次打开session
    '''
    core.chat_loop(session=session,client=client)

if __name__=="__main__":
    main()