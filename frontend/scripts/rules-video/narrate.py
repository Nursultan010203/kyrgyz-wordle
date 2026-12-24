"""Озвучка видео с правилами кыргызским голосом.

    pip install torch transformers
    python narrate.py <папка модели kyrgyz-ai/TTS_small> voice

Голос: https://huggingface.co/kyrgyz-ai/TTS_small, лицензия CC BY-NC 4.0 —
обязательно указывать автора, нельзя использовать в коммерческих целях.
Можно заменить любой файл voice/*.wav своей записью с тем же именем.
"""
import json
import sys
import wave

import numpy as np
import torch
from transformers import AutoTokenizer, VitsModel

torch.set_num_threads(4)
sys.stdout.reconfigure(encoding="utf-8")
model_dir, out = sys.argv[1:3]
# scene -> sentences; numbers are spelled out, no punctuation (the model drops it)
LINES = {
    "title": ["Саламатсызбы", "Оюндун эрежелери менен таанышыңыз"],
    "board": ["Беш тамгалуу жашыруун сөздү алты аракетте табыңыз"],
    "type": ["Сөздү жазып киргизүү баскычын басыңыз"],
    "yellow": ["Сары түс", "Тамга сөздө бар бирок башка орунда"],
    "grey": ["Боз түс", "Бул тамгалар сөздө жок"],
    "again": ["Дагы бир сөз жазыңыз"],
    "green": ["Жашыл түс", "Тамга сөздө бар жана өз ордунда"],
    "guess": ["Түстөргө карап сөздү табыңыз"],
    "win": ["Азамат", "Сөз үч аракетте табылды"],
    "points": ["Канчалык аз аракет кетсе ошончолук көп упай аласыз"],
    "streak": ["Күн сайын катары менен тапсаңыз кошумча упай берилет", "Эң көбү жыйырма беш упай"],
    "modes": [
        "Оюндун эки режими бар",
        "Күндүн сөзү күнүнө бир жолу ойнолот",
        "Чексиз режимде упай беш эсе аз",
        "Күнүнө алгачкы үч оюн гана эсептелет",
    ],
    "end": ["Рейтингге кирүү үчүн аккаунтуңузга кириңиз", "Ийгилик"],
}
tok = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
model = VitsModel.from_pretrained(model_dir, local_files_only=True, use_safetensors=True).eval()
sr = model.config.sampling_rate
vocab = set(tok.get_vocab())
model.speaking_rate = 0.92
model.noise_scale = 0.6
model.noise_scale_duration = 0.6


def trim(a):
    n = int(sr * 0.01)
    e = np.array([np.sqrt((a[i : i + n] ** 2).mean()) for i in range(0, len(a) - n, n)])
    k = np.where(e > e.max() * 0.03)[0]
    return a[max(0, k[0] * n - n * 4) : (k[-1] + 9) * n]


times = {}
for name, sentences in LINES.items():
    parts, marks, pos = [], [], 0
    for i, s in enumerate(sentences):
        missing = {c for c in s.lower() if c not in vocab} - {" "}
        if missing:
            print("NOT IN VOCAB", name, missing)
        torch.manual_seed(7)
        with torch.no_grad():
            a = model(**tok(s, return_tensors="pt")).waveform[0].numpy()
        a = trim(a)
        a = a / np.abs(a).max() * 0.85
        if i:
            gap = np.zeros(int(sr * 0.35))
            parts.append(gap)
            pos += len(gap)
        marks.append(round(pos / sr, 2))
        parts.append(a)
        pos += len(a)
    a = np.concatenate(parts)
    with wave.open(f"{out}/{name}.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((a * 32767).astype("<i2").tobytes())
    times[name] = {
        "length": round(len(a) / sr, 2),
        "marks": marks,
        "chars_per_s": round(sum(map(len, sentences)) / (len(a) / sr), 1),
    }
print("space in vocab:", " " in vocab, "ids:", tok("Сөз үч")["input_ids"], tok.convert_ids_to_tokens(tok("Сөз үч")["input_ids"]))
print(sr)
for k, v in times.items():
    print(k, json.dumps(v))
