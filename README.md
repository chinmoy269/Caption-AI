# Caption AI

Caption AI turns a photo or short video into social media captions. Choose a language, add the story behind the moment, and compare suggestions with the recommended caption first.

For example, upload a sunset photo, select **Bengali**, and enter *“Make it sound like a quiet evening after a long week. No hashtags.”* You can then switch a favourite caption to English or Hindi and copy the version you prefer.

## What you can upload

| Media | Formats | Limits | Results |
| --- | --- | --- | --- |
| Photo | JPG, PNG, WebP | 10 MB | 5 captions, short, medium or long |
| Video | MP4 | 50 MB and 60 seconds | 3 short captions |

- Drag and drop one file or choose it from your device. Preview it before generating.
- Let the app choose a tone or select one such as poetic, funny, nostalgic or professional.
- Generate captions in English, Bengali, Hindi, Benglish, Hinglish, Marathi, Tamil, Telugu or Punjabi. Choose **Other language** to enter another language.
- Translate individual captions into English, Hindi or Bengali. Switch back to **Original** at any time.
- Use **Regenerate** for fresh suggestions or **Copy** to copy the displayed version.

## Run locally on Windows

You need Python 3, a browser, an internet connection and a Gemini API key. The app uses the Python standard library, HTML, CSS and JavaScript. No package installation or database is required.

### 1. Get the project

If you already have the project, open PowerShell in the folder containing `app.py` and skip to step 2. Otherwise, use Git to clone it.

```powershell
git clone https://github.com/chinmoy269/Caption-AI.git
cd Caption-AI
```

### 2. Configure your API key

Create a key in [Google AI Studio](https://aistudio.google.com/apikey). Create a file named `.env` beside `app.py` and replace the placeholder below with your key.

```dotenv
GEMINI_API_KEY=your_api_key_here
```

Keep the key private. The backend also accepts the `GEMINI_API_KEY` environment variable, which takes precedence over the file.

### 3. Start the app

Double-click `Start-Caption-AI.cmd` or run the following command.

```powershell
python app.py --open
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) if the browser does not open automatically. Keep the terminal open while using the app. Press **Ctrl+C** in that terminal to stop it.

## Privacy and API usage

**The website runs locally. Caption generation and translation use an external service.** The Python server listens only on the local computer and calls Gemini 3.1 Flash-Lite.

- **Preview** stays in the browser. The app processes uploads in memory and saves no upload history.
- **Generate** sends your media, including video audio, your note and caption settings to the service. **Regenerate** sends the media again and may include earlier suggestions to reduce repetition.
- **Translate** sends the original caption text and target language without uploading the media again. Each card remembers its translations while those results are displayed.
- Free-tier requests are subject to quotas. Avoid personal, confidential or sensitive content. Review the [API terms](https://ai.google.dev/gemini-api/terms) and [pricing](https://ai.google.dev/gemini-api/docs/pricing) before use.

The repository ignores `.env`, `.env.*`, `photo/` and `__pycache__/`. Check `git status` before committing, especially if you keep sample media elsewhere.

## Checks and troubleshooting

Run these commands from the project folder.

| Command | What it checks |
| --- | --- |
| `python -m unittest -v` | Offline tests for caption generation, translation, upload validation and access restrictions using simulated API responses |
| `python check_gemini.py --local-check` | Whether the key is present and passes the local format check |
| `python check_gemini.py` | Live API access using a generated sample image. This uses API quota. |

If the key is missing, make sure the filename is `.env` and Windows has not added a `.txt` extension. If the server reports that the address is already in use, check whether Caption AI is already running on port 8765.

## Author

[Chinmoy Samanta](https://github.com/chinmoy269) · © 2026 Chinmoy Samanta. All rights reserved.
