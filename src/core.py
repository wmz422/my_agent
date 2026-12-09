import json
import os
from openai import OpenAI
import requests
import subprocess
from tools import ToolContext

#MEMORYPATH='/Users/wangmingzhang/code/agent/src/tmp/memory'
API_KEY=os.environ.get("DEEPSEEK_API_KEY")#这个只有web搜索还在用，后面优化掉

class Session:
    def __init__(self,title:str=None,system_prompt:str="you are a helpful assistant",session_path:str='/Users/wangmingzhang/code/agent/src/tmp/memory',memory_path:str=None):
        self.title=title
        self.system_prompt=system_prompt
        self.memory_path=memory_path#必须是觉得路径，不存在默认没有长期记忆
        self.session_path=os.path.join(session_path,title+".json")
        if os.path.exists(self.session_path):#如果给了路径就读
            with open(self.session_path,"r",encoding="utf-8") as f:
                self.history=json.load(f)
                #TODO：检查长期记忆是否修改，如果修改重新在末尾注入
        else:#没给就根据title创建
            self.history=list()
            system_content=self.make_system_content(self.system_prompt,self.memory_path)
            self.add_record({'role': 'system', 'content': system_content})#如果没有read路径就直接创建一个新的文件

    def make_system_content(self,system_prompt:str=None,memory_path:str=None)->str:
        system_content = system_prompt
        if memory_path is not None:
            with open(file=memory_path,mode='r',encoding="utf-8") as f:
                memory=f.read()
                system_content = (
            f"{system_prompt}\n\n"#python会自动拼接括号里相邻的字符串
            "The following block contains long-term memory about the user.\n"
            "Use it as background context. If it conflicts with the user's "
            "current explicit statements, follow the current statements.\n"
            "Later memory updates supersede this snapshot.\n\n"
            "<long_term_memory>\n"
            f"{memory}\n"
            "</long_term_memory>"
        )
        return system_content


    def add_record(self,record:str):#每次添加记录时写历史文件
        self.history.append(record)
        with open(self.session_path,"w",encoding="utf-8") as f:
            json.dump(self.history,f,ensure_ascii=False,indent=2)


class AgentCore:#一个agent应用需要规定client和io方式，可以切换session
    def __init__(self,io,tools):
        #self.client=client这里做一个待定，client到底是参数还是属性
        self.io=io
        self.tools=tools#工具列表
        #breakpoint()
        



    def agent_loop(self,items,client,session):#这里是agent的loop，自动调用工具，返回一个结果
        ctx=ToolContext(memory_path=session.memory_path,io=self.io)
        while(len(items)):
            for item in items:
                if item.name in self.tools:
                    arg=json.loads(item.arguments)
                    result=self.tools[item.name](ctx,**arg)
                    session.add_record(
                        {
                            "type":"function_call_output",
                            "call_id":item.call_id,
                            "output":result
                        }
                    )
                #breakpoint()
            response=client.responses.create(
                model="deepseek-flash",
                input=session.history,
                tools=self.tools.schema
            )
            message,reasoning,function_call=self.apply_response(response,session)
            items=function_call
        return response
            

    def apply_response(self,response,session):
        #breakpoint()
        reasoning=None
        function_call=list()
        message=None
        for item in response.output:#把response里面的思维链或者答案加入列表
            if item.type=="message":
                self.io.show_answer(response.output_text)#这一步很关键
                message=item
            elif item.type=="reasoning":
                reasoning=item
            elif item.type=="function_call":
                function_call.append(item)
            session.add_record(item.model_dump())
        return message,reasoning,function_call

    def chat_loop(self,client,session):
        #breakpoint()
        while True:
            user_input=self.io.read_prompt("你:")
            if user_input==None:#结束标志
                break
            response=self.run_turn(client,session,user_input)
            assert response!=None
            #print(response==None)

        
    def run_turn(self,client,session,user_input):
        #breakpoint()
        session.add_record({"role":"user","content":user_input})
        response=client.responses.create(
            model="deepseek-flash",
            input=session.history,
            tools=self.tools.schema
        )
        message,reasoning,function_call=self.apply_response(response,session)
        if len(function_call):
            response=self.agent_loop(function_call,client,session)#用agent_loop的最终答案替代
        return response

        
