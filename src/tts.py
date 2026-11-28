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
from __future__ import annotations

import os
import queue
import re
import threading
import time

import requests
import sounddevice as sd

TTS_URL = "https://api.deepseek.com/v1/tools/tts"
SAMPLE_RATE = 24000     # 服务端 pcm 固定 24kHz / 16bit / 单声道
SAMPLE_BYTES = 2        # int16
CHUNK = 4800            # 约 100ms
DEBUG = os.environ.get("VOICE_DEBUG") == "1"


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
        if len(buf) >= min_len:
            out.append(buf.strip())
            buf = ""
    if buf.strip():                    # 收尾：没有标点结尾的最后一句
        out.append(buf.strip())
    return out


class Speaker:
    def __init__(self, voice: str = "stella", warmup: bool = True):
        key = os.environ.get("DEEPSEEK_API_KEY")
        if not key:
            raise RuntimeError("环境变量 DEEPSEEK_API_KEY 未设置")

        self.voice = voice
        # 常开输出流：设备初始化只付一次，省掉每次 ~0.9s 的进程启动
        self._out = sd.RawOutputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="int16"
        )
        self._out.start()

        self._http = requests.Session()          # 复用 TLS
        self._http.headers["Authorization"] = f"Bearer {key}"

        self._texts: queue.Queue = queue.Queue()  # 待合成
        self._pcm: queue.Queue = queue.Queue()    # 待播放

        self._synth_thread = threading.Thread(target=self._synth, daemon=True)
        self._play_thread = threading.Thread(target=self._play, daemon=True)
        self._synth_thread.start()
        self._play_thread.start()

        if warmup:                                # 预热连接，不阻塞启动
            threading.Thread(target=self._warmup, daemon=True).start()

    # ---------------- 对外接口 ----------------

    def say(self, text: str) -> None:
        """非阻塞：切句后入队。可以在一轮里反复调用。"""
        for s in split_sentences(text):
            self._texts.put(s)

    def wait(self, timeout: float | None = None) -> None:
        """等队列里所有句子播完。仅用于脚本/测试，调用后不可再 say。"""
        self._texts.put(None)
        self._play_thread.join(timeout)

    def close(self) -> None:
        """退出用：立刻停，不等剩余音频。"""
        try:
            self._out.abort()
        except Exception:
            pass
        try:
            self._out.close()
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
            s = self._texts.get()
            if s is None:
                self._pcm.put(None)
                return
            try:
                self._request_one(s)
            except Exception as e:
                print(f"[tts] 失败：{e}")

    def _request_one(self, text: str) -> None:
        t0 = time.perf_counter()
        first = None
        with self._http.post(
            TTS_URL,
            json={"text": text, "voice_id": self.voice, "format": "pcm"},
            stream=True,
            timeout=120,
        ) as r:
            r.raise_for_status()
            buf = b""
            for chunk in r.iter_content(CHUNK):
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
    sp.say("你好，这是第一句，应该马上就能听到。")
    sp.say("这是第二句，它在第一句播放的时候就已经在合成了。")
    sp.wait()
    sp.close()
    print("播放完成")