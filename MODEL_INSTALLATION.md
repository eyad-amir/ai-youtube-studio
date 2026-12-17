# Optional local inference

Install [Ollama for Windows](https://ollama.com/download) only if desired. Set the user environment variable OLLAMA_MODELS to E:\AIYouTubeStudio\models before starting Ollama. Restart Ollama, confirm free space and review the model license before a pull. Start with a small quantized multilingual model such as qwen2.5:1.5b. Set the same installed tag in Settings.

Keep the endpoint on 127.0.0.1:11434. Use AIYT_PERFORMANCE_PROFILE=lightweight in .env for CPU inference. The provider checks installed tags, requests structured scripts with up to two attempts, a 4096-token context and immediate unloading. An unavailable model leads to a labeled deterministic template. No local model was installed, benchmarked or certified to fit 4 GB.
