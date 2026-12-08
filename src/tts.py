"""文本转语音并播放。

用法：
    from tts import Speaker
    sp = Speaker()
    sp.say("你好")      # 非阻塞
    sp.wait()           # 脚本/测试用：等播完
    sp.close()          # 退出用：立即停

环境变量：
    DEEPSEEK_API_KEY   必填
    VOICE_DEBUG=1      打印每句的首块/完成耗时
"""
import os
import queue
import re
import threading
import time

import requests
import sounddevice as sd

TTS_URL = "https://api.deepseek.com/v1/tools/tts"
SAMPLE_RATE = 24000     # 服务端 pcm 固定 24kHz / 16bit / 单声道，ds api规定，pcm文件没有头文件，采样如果我用48kHz的采样频率播放24kHz的音频，就会变成加速，声调变高
SAMPLE_BYTES = 2        # int16，表示每个采样点能用多少刻度表示震幅
CHUNK = 4800            # 约 100ms，因为SAMPLE_RATE*SAMPLE_BYTES=48000
DEBUG = os.environ.get("VOICE_DEBUG") == "1"# ？


def split_sentences(text: str, min_len: int = 12, first_short: bool = True) -> list[str]:
    """按句号/问号/叹号/换行切句；首句原样发，其余攒够 min_len 再发。"""
    parts = [p for p in re.split(r"(?<=[。！？!?\n])", text) if p.strip()]
    if not parts:
        return []
    out, buf = [], ""
    for i, p in enumerate(parts):
        if i == 0 and first_short:     # 首句不合并，尽快出声
            out.append(p.strip())
            continue
        buf += p
        if len(buf) >= min_len:#每个句子块最少12 个字符
            out.append(buf.strip())
            buf = ""
    if buf.strip():                    # 收尾：没有标点结尾的最后一句
        out.append(buf.strip())
    return out


class Speaker:
    def __init__(self, voice: str = "stella", warmup: bool = True):#warmup是还没有请求时先把https连接起来
        key = os.environ.get("DEEPSEEK_API_KEY")
        if not key:
            raise RuntimeError("环境变量 DEEPSEEK_API_KEY 未设置")

        self.voice = voice
        # 常开输出流：设备初始化只付一次，省掉每次 ~0.9s 的进程启动
        self._out = sd.RawOutputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="int16"
        )#不是播放器，讲Raw（纯bytes）按照我给的节奏送入声卡
        self._out.start()#启动已经创建好的音频流，让底层音频处理开始运行

        self._http = requests.Session()          # 复用 TLS，创建一个会话对象，用来管理连接池、公共请求头、Cookie 等，并不直接建立连接
        self._http.headers["Authorization"] = f"Bearer {key}"

        #为了协调独立的生产和消费过程，我们引入缓冲区或队列；把数据按顺序、分批传递和处理的方式，称为流式处理。
        self._texts: queue.Queue = queue.Queue()  # 待合成
        self._pcm: queue.Queue = queue.Queue()    # 待播放

        self._synth_thread = threading.Thread(target=self._synth, daemon=True)#daemon=True表示如果主线程结束后，程序不用等这个线程结束
        self._play_thread = threading.Thread(target=self._play, daemon=True)
        self._synth_thread.start()#启动进程
        self._play_thread.start()

        if warmup:                                # 预热连接，不阻塞启动
            threading.Thread(target=self._warmup, daemon=True).start()

    # ---------------- 对外接口 ----------------

    def say(self, text: str) -> None:
        """非阻塞：切句后入队。可以在一轮里反复调用。"""
        for s in split_sentences(text):#放到待合成的queue里面
            self._texts.put(s)#切后进入队列

    def wait(self, timeout: float | None = None) -> None:
        """等队列里所有句子播完。仅用于脚本/测试，调用后不可再 say。"""
        self._texts.put(None)
        self._play_thread.join(timeout)#等待这个线程结束，最多等timeout，timeout后只会停止等待，不会停止进程

    def close(self) -> None:
        """退出用：立刻停，不等剩余音频。"""
        try:
            self._out.abort()#停止音频流，流仍然打开，可以再次 start()，丢弃环形缓冲区的数据中未消耗的数据
        except Exception:
            pass
        try:
            self._out.close()#流已关闭，需要创建新的流对象才能继续播放，流仍在运行时，也会丢弃待播放数据
        except Exception:
            pass

    # ---------------- 内部 ----------------

    def _warmup(self) -> None:
        """提前建连，把 TLS 握手挪到用户看不见的地方。"""
        try:
            with self._http.post(
                TTS_URL,
                json={"text": "嗯", "format": "pcm"},
                stream=True,
                timeout=10,
            ) as r:
                r.raw.read(64)
        except Exception:
            pass

    def _synth(self) -> None:
        while True:
            s = self._texts.get()#没有数据会阻塞
            if s is None:
                self._pcm.put(None)#None不是没有数据，而是结束的哨兵标志
                return
            try:
                self._request_one(s)
            except Exception as e:
                print(f"[tts] 失败：{e}")

    def _request_one(self, text: str) -> None:
        t0 = time.perf_counter()
        first = None
        '''
        如果 raise_for_status() 或读取过程中抛出异常，程序可能跳过最后的 r.close()。
        自动关闭这次 HTTP 响应 r，释放它占用的资源。不一定断开底层 TCP 连接：如果响应已完整读取且连接可复用，`Session` 会把连接留在连接池里，供下次请求使用。
        r = self._http.post(...)
        r.raise_for_status()
        # 读取响应……
        r.close()

        with as 近似
        r = self._http.post(...)
        try:
            r.raise_for_status()
            # 读取响应……
        finally:
            r.close()  # 无论前面是否报错，都执行

        

        '''
        with self._http.post(
            TTS_URL,
            json={"text": text, "voice_id": self.voice, "format": "pcm"},
            stream=True,#stream=True时，不用等得到所有的响应，就得到r，后面的 iter_content() 如果暂时没有新数据，会阻塞
            timeout=120,
        ) as r:
            r.raise_for_status()#检查r的错误状态
            buf = b""#空的字节串，bytes不可变
            for chunk in r.iter_content(CHUNK):#人为分块，这样就可以分块处理，不用全部处理完再输出
                if first is None:
                    first = time.perf_counter() - t0
                buf += chunk
                n = len(buf) - len(buf) % SAMPLE_BYTES   # 只发整数个采样
                if n:
                    self._pcm.put(buf[:n])
                    buf = buf[n:]
            # 末尾若剩单字节就丢弃：半个采样发不出声
        if DEBUG:
            print(f"[tts] {len(text)}字 首块 {first or -1:.2f}s "
                  f"完成 {time.perf_counter() - t0:.2f}s")

    def _play(self) -> None:
        while True:
            chunk = self._pcm.get()
            if chunk is None:
                return
            self._out.write(chunk)      # 阻塞到写完 ≈ 播完


if __name__ == "__main__":
    sp = Speaker()
    
    sp.say
    sp.say("你好，这是第一句，应该马上就能听到。")
    sp.say("这是第二句，它在第一句播放的时候就已经在合成了。")
    sp.wait()
    sp.close()
    print("播放完成")