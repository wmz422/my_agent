import json
import os
import requests
import subprocess
from typing import Callable,Any#不会自动静态检查
from dataclasses import dataclass


API_KEY=os.environ.get("DEEPSEEK_API_KEY") #os.environ类似一个字典

class Tool:
    def __init__(self,name:str,schema:str,func:Callable)->None:
        self.schema=schema
        self.func=func
        self.name=name
    def __call__(self,*args,**kwargs)->object:#Everything is assignable to object, but you must isinstance()-narrow before touching it. Safe by default. 
        return(self.func(*args,**kwargs))

class Tools:
    def __init__(self)->None:
        self.schema=list()
        self.tools=dict()#str:Callable

    def append(self,tool:Tool)->Any:
        if tool.name not in self.tools:
            self.schema.append(tool.schema)
            self.tools[tool.name]=tool.func
        else:
            raise("tool name existed")

    def __contains__(self,tool:str)->bool:
        return (tool in self.tools)

    def __getitem__(self,tool:str)->Callable:
        return self.tools[tool]


@dataclass
class ToolContext:#一个工具除了模型生成的参数可能需要其他层面的参数，暂时设计在这个类里面
    #longterm_memory相关工具需要session里面的memory_path
    memory_path:str | None
    io:Any#这样写对吗


tools=Tools()

run_bash_schema={
    "type":"function",
    "name":"run_bash",
    "description":"Execute a bash command inside an isolated sandbox and return its exit code, stdout, and stderr. Use this tool to inspect files, search code, run tests, build projects, or install dependencies. Commands are limited to a single working directory, cannot access the network, and are terminated after reaching the timeout. Prefer read-only commands; never run destructive commands such as rm -rf, mkfs, reboot, or anything requiring sudo.",
    "parameters":{
        "type":"object",
        "properties":{
            "command":{
                "type":"string",
                "description":"The bash command to execute, for example: ls -la or pytest -q tests/"
            },
            "timeout_ms":{
                "type": "integer",
                "description": "Maximum execution time in milliseconds before the process is killed. Defaults to 30000, maximum 120000.",
                "default":30000
            },
            "workdir": {
                "type": "string",
                "description": "Working directory for the command, relative to the sandbox root.",
                "default": "."
            }
        },
        "required": ["command"]
    }
}

def run_bash(ctx:ToolContext,command:str,timeout_ms:int=30000,workdir:str=".")->str:
    ctx.io.show_answer(f"bash permission request:\n{command}\nYes or No:")
    user_input=None
    while(user_input!="Yes" and user_input!="No"):#不对的话重新输入
        user_input=ctx.io.read_prompt()
    if user_input=="No":
        return json.dumps({"error": "run_bash permission rejected by user"})
    else:
        try:
            p=subprocess.run(
                command,
                shell=True,
                capture_output=True,#经过 /bin/sh，支持 | && > 等语法
                text=True,#输出解码成 str（不是 bytes）
                timeout=timeout_ms/1000,
                cwd="/Users/wangmingzhang/code/agent",
                stdin=subprocess.DEVNULL,#stdin 接黑洞，防交互卡死
            )
            return json.dumps({
                "exit_code":p.returncode,
                "stdout":p.stdout[-4000:],
                "stderr":p.stderr[-2000:],
            },ensure_ascii=False)#原样保留中文，不然会转成`\uXXXX` 转义序列
        except subprocess.TimeoutExpired:
            return json.dumps({"error":"timeout"})
        except Exception as e:
            return json.dumps({"error":str(e)})

tools.append(Tool("run_bash",run_bash_schema,run_bash))

web_search_schema={
    "type":"function",
    "name":"web_search",
    "description":"finds web pages for a query and returns structured results. ",
    "parameters":{
        "type":"object",
        "properties":{
            "query":{
                "type":"string",
                "description":"The search query must contain 1 to 128 Unicode characters, cannot be all whitespace, and supports the query operators listed below.",
            },
            "count":{
                "type": "integer",
                "description": "The number of results to return, between 1 and 50.",
                "default": 10
            },
            "need_content":{
                "type":"boolean",
                "description":"Whether to return page content in content, which is always an empty string when false.",
                "default": False
            }
        },
        "required": ["query"]
    }
}

def web_search(ctx:ToolContext,query:str,count:int=10,need_content:bool=False)->str:
    response=requests.post(
        "https://api.deepseek.com/v1/tools/search",
        headers={
            "Authorization":f"Bearer {API_KEY}",
        },
        json={
            "query": query,
            "count": count,
            "need_content": need_content,
        },
    )
    response.raise_for_status()
    lines=list()
    for i, r in enumerate(response.json()["results"], 1):
        #breakpoint()
        title = r.get("title", "")
        url = r.get("url", "")
        summary = r.get("summary", "")
        lines.append(f"{i}. {title}\n   URL: {url}\n   summary: {summary}")
    return "\n\n".join(lines)

tools.append(Tool("web_search",web_search_schema,web_search))

web_fetch_schema={
    "type":"function",
    "name":"web_fetch",
    "description":"retrieves a single web page and returns its content as Markdown.",
    "parameters":{
        "type":"object",
        "properties":{
            "url":{
                "type":"string",
                "description":"The page URL to fetch, which must be at most 8192 characters, an HTTP or HTTPS URL with a host, and must not contain a username or password.",
            },
        },
        "required": ["url"]
    }
}

def web_fetch(ctx:ToolContext,url:str)->str:
    response = requests.post(
        "https://api.deepseek.com/v1/tools/fetch",
        headers={
            "Authorization": f"Bearer {API_KEY}",
        },
        json={"url": url},
    )
    response.raise_for_status()
    
    page = response.json()
    return f"{page.get("title","")}\n{page.get("content","")}"

tools.append(Tool("web_fetch",web_fetch_schema,web_fetch))
#breakpoint()

read_longterm_memory_schema = {
    "type": "function",
    "name": "read_longterm_memory",
    "description": (
        "Read the complete current contents of long-term memory. "
        "Use this to retrieve the latest saved memory before updating it."
    ),
    "parameters": {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    },
}

def read_longterm_memory(ctx:ToolContext)->str: #现在一个问题是memory的路径在session下面，tool只被import没有办法获得session的信息
    memory_path=ctx.memory_path
    if(ctx.memory_path==None):#目录不存在说明这个session不启用longterm memory
        return "Error: Long-term memory is not enabled for this session."
    else:
        with open(file=memory_path,mode='r',encoding="utf-8") as f:
            memory=f.read()
        return memory

tools.append(Tool("read_longterm_memory",read_longterm_memory_schema,read_longterm_memory))

MAX_MEMORY_CHARS=5000
write_longterm_memory_schema = {
    "type": "function",
    "name": "write_longterm_memory",
    "description": (
        "Replace the entire long-term memory with new_content. "
        "Use this tool when the user explicitly asks you to remember something, "
        "or when you determine that information is particularly important "
        "and likely to remain useful in future conversations. "
        "Respect any user instruction not to retain information. "
        "Read the current memory first, incorporate the new information, "
        "and preserve existing information that remains relevant. "
        "This overwrites the file; it does not append. "
        "Always provide the complete updated memory, not just the new entries. "
        "An empty string clears all memory. "
        f"The content must not exceed {MAX_MEMORY_CHARS} characters. "
        "If a write is rejected because the content exceeds this limit, "
        "you may autonomously condense the entire proposed memory and retry "
        "without asking the user. Remove redundancy, merge related entries, "
        "and shorten wording while preserving important facts, user preferences, "
        "current commitments, and the new information being added. "
        "Do not introduce unsupported information."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "new_content": {
                "type": "string",
                "description": (
                    "The complete updated memory text, including existing "
                    "information that should be retained."
                ),
                "maxLength": MAX_MEMORY_CHARS,
            },
        },
        "required": ["new_content"],
        "additionalProperties": False,
    },
}

def write_longterm_memory(ctx:ToolContext,new_content:str)->None:
    memory_path=ctx.memory_path
    if(ctx.memory_path==None):#目录不存在说明这个session不启用longterm memory
        return "Error: Long-term memory is not enabled for this session."
    elif(len(new_content)>MAX_MEMORY_CHARS):
        return (
            f"Error: Content exceeds the {MAX_MEMORY_CHARS}-character limit "
            f"(received {len(new_content)} characters). "
            "Memory was not modified. Condense the entire proposed memory "
            "while preserving important information, then retry within the limit."
        )
    else:
        with open(file=memory_path,mode='w',encoding='utf-8') as f:
            f.write(new_content)
    return (
        "Success: Long-term memory was replaced "
        f"with {len(new_content)} characters."
    )
        
tools.append(Tool("write_longterm_memory",write_longterm_memory_schema,write_longterm_memory))


