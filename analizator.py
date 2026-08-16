import re
from functools import lru_cache
import librosa
import torch
from faster_whisper import WhisperModel
from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor

@lru_cache(maxsize=1)
def zaladuj_modele():
    model_whisper = WhisperModel("small", device="cuda", compute_type="float16")
    procesor_fonetyczny = Wav2Vec2Processor.from_pretrained("facebook/wav2vec2-lv-60-espeak-cv-ft")
    model_fonetyczny = Wav2Vec2ForCTC.from_pretrained("facebook/wav2vec2-lv-60-espeak-cv-ft").to("cpu")
    return model_whisper, procesor_fonetyczny, model_fonetyczny

def pobierz_tekst(path, model_whisper):
    segmenty, _ = model_whisper.transcribe(
        path,
        beam_size=5,
        language="en",
        condition_on_previous_text=False
    )
    return " ".join(segment.text.strip() for segment in segmenty).strip()

def pobierz_fonemy(path, procesor_fonetyczny, model_fonetyczny):
    model_fonetyczny.to("cuda")
    try:
        dane_audio, probkowanie = librosa.load(path, sr=16000, mono=True)
        dane_wejsciowe = procesor_fonetyczny(dane_audio, sampling_rate=probkowanie,
                                             return_tensors="pt").input_values.to("cuda")
        with torch.no_grad():
            prawdopodobienstwa = model_fonetyczny(dane_wejsciowe).logits
        przewidywania = torch.argmax(prawdopodobienstwa, dim=-1)
        zapis_ipa = procesor_fonetyczny.batch_decode(przewidywania)[0]
        return zapis_ipa.strip()
    finally:
        model_fonetyczny.to("cpu")
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

def analizuj_audio(path):
    model_whisper, procesor_fonetyczny, model_fonetyczny = zaladuj_modele()
    tekst = pobierz_tekst(path, model_whisper)
    tekst_czysty = re.sub(r"[^\w\s]", "", tekst).strip()

    if not tekst_czysty:
        return "", ""

    fonemy = pobierz_fonemy(path, procesor_fonetyczny, model_fonetyczny)
    return tekst, fonemy