import sounddevice as sd
import wave
import time
import requests
import os

class Record:
    def __init__(self,):
        self.stream=sd.RawInputStream(
            samplerate=16000,#1s 采样率
            channels=1,
            dtype="int16",
            blocksize=1600,#1600个采样点callback一次
            callback=self._audio_callback#1s 10次回调，回调发生在底层进程
        )
        self._audio_chuck=[]

    def start(self):
        self.stream.start()

    def stop(self):
        self.stream.stop() 
        self.stream.close()
        return self._transcribe()
    
    def _audio_callback(self,indata,frames,time,status):#后面3个参数是回调规定又底层的回调者给出
        self._audio_chuck.append(bytes(indata))
        #bytes() 是 Python 内置的类型构造函数，用于将数据转换成一个不可变的字节序列。如果直接append
        #append的是引用，不会复制，为了防止底层内存释放bytes会把数据复制一份
    def _write_file(self,path:str="test.wav"):
        with wave.open(f="test.wav",mode="wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)#对应int16
            f.setframerate(16000)#前面这3个设置文件头
            audio_data=b"".join(self._audio_chuck)#用b""作为分隔连接后面的chuck            
            f.writeframes(audio_data)

    def _transcribe(self,path:str="test.wav")->str:
        self._write_file(path)
        with open(path,"rb") as f:
            r=requests.post(
                "https://api.deepseek.com/v1/tools/asr",
                headers={"Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}"},
                files={"file":(os.path.basename(path),f,"audio/wav")},
                timeout=60,
            )
        r.raise_for_status()
        return r.json()["text"]

if __name__=="__main__":
    record=Record()
    record.start()
    time.sleep(10)
    text=record.stop()
    print(text)