# Local AI Model Installation Guide (4 GB VRAM Optimized)

AI YouTube Studio works out of the box in **Zero-Cost Mode** with zero mandatory downloads. To upgrade script generation from the built-in deterministic studio engine to a local quantized multilingual LLM (supporting English & Arabic):

## 1. Install Ollama (Free & Local)
1. Download Ollama for Windows from https://ollama.com/download
2. **Important for Low `C:` Disk Space**: Set the Windows environment variable `OLLAMA_MODELS` to your larger drive (e.g., `E:\OllamaModels`) before pulling models so `C:` stays free!

## 2. Pull a 4 GB VRAM-Safe Multilingual Model
Your NVIDIA Quadro T2000 Max-Q has **4096 MiB VRAM**. Stick to **1.5B–3B Q4_K_M** models so VRAM never overflows:

```powershell
# Recommended Balanced Model (~2.0 GB, strong Arabic + English)
ollama pull qwen2.5:3b

# Ultra-Light Alternative (~1.0 GB, fastest)
ollama pull qwen2.5:1.5b
```

AI YouTube Studio automatically detects Ollama at `http://127.0.0.1:11434`, runs only one heavy task at a time, and sends `keep_alive: 0` immediately after every generation to unload VRAM before FFmpeg rendering starts.

## 3. Optional Local TTS & STT Enhancements
- **Egyptian Arabic TTS (Free)**: Built-in `edge-tts` supports `ar-EG-ShakirNeural` and `ar-EG-SalmaNeural` (requires internet).
- **100% Offline TTS**: Built-in Windows SAPI works offline automatically, or upload your own voice recording in Video Studio.
- **Optional Piper Offline TTS**: Place `piper.exe` in PATH for offline MSA Arabic (`ar_JO`) and English ONNX voices.
- **Optional Faster Whisper**: `pip install faster-whisper` (uses CPU `int8` to keep VRAM free).
