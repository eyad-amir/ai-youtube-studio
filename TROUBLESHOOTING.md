# Troubleshooting

- A port conflict means another listener owns 8765. Close the matching studio instance normally. The stop helper checks its working directory and command line.
- An empty library after an upgrade can mean the previous .env resolved paths under backend. Stop the app and set absolute AIYT_DATA_DIR, AIYT_PROJECTS_DIR and AIYT_ASSETS_DIR to the existing directories. Keep the original secrets folder with the database.
- A vault error can indicate a different Windows user or machine. Keep the protected key and encrypted database intact. Reauthorize if recovery is impossible.
- If a web voice fails, try another voice or upload a recording. For Arabic, avoid relying on the default Windows English voice.
- If NVENC is listed but fails to initialize, the studio uses CPU encoding. Restart after driver changes to refresh the cached capability check.
- If the model tag is missing, check Ollama and match the exact installed name. Templates require editorial rewriting.
- If npm fails, review the setup output. Install Node with npm and run setup again. A large Vite chunk warning does not prevent launch.
