import json
import os
import requests
import subprocess
from typing import Callable,Any#不会自动静态检查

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

def run_bash(command:str,timeout_ms:int=30000,workdir:str=".")->str:
    print(f"bash permission request:\n{command}")
    user_input=None
    while(user_input!="Yes" and user_input!="No"):
        user_input=input("Yes or No:")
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

def web_search(query:str,count:int=10,need_content:bool=False)->str:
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

def web_fetch(url:str)->str:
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



'''def read_longterm_memory()->str: 
现在一个问题是memory的路径在session下面，tool只被import没有办法获得session的信息
'''


