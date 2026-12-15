# JARVIS Windows Starter

A beginner-friendly, local-first Windows desktop assistant starter.

## What works in v1

- Desktop chat interface (Tkinter; included with standard Python installations)
- Save and recall notes using a local SQLite database
- Search filenames in Desktop, Documents and Downloads
- Open a file/folder using its full path
- Open Desktop, Documents and Downloads
- Launch Notepad, Calculator and (if configured in PATH) VS Code
- Optional local AI chat through Ollama

This first version does **not** listen to a microphone, read every file's contents, control arbitrary applications, or run arbitrary terminal commands. Those will be added in later phases.

## Requirements

- Windows 10 or 11
- Python 3.11 or newer (64-bit recommended)
- No Python packages are required for the base version
- Optional: Ollama for local AI chat

## Install Python

In PowerShell, check whether Python is already installed:

```powershell
py --version
```

If that command is unavailable, install Python from https://www.python.org/downloads/windows/
During installation, select **Add python.exe to PATH**.

Close and reopen PowerShell after installing.

## Run JARVIS

1. Extract the ZIP to a folder, for example:

   `C:\Users\YOUR_USERNAME\Documents\JARVIS-Windows-Starter`

2. Open PowerShell in that folder.

3. Run:

```powershell
py main.py
```

No `pip install` is needed for the base version.

## First commands to try

```text
help
remember My main project is MATCHDAY, built with React, Express and Firebase.
recall
recall MATCHDAY
find attachment
open downloads
launch notepad
status
```

To open a file by its full path, use:

```text
open C:\Users\YOUR_USERNAME\Documents\report.pdf
```

The `find` command searches filenames, not document contents. Initial search roots are Desktop, Documents and Downloads.

## Optional: add a local AI model with Ollama

Your laptop has 8 GB RAM and no dedicated GPU. Start with a small model, not a large one. A 1.5B parameter model is a reasonable experiment, but CPU responses may be slow and available memory varies.

1. Install Ollama for Windows from:

   https://ollama.com/download/windows

2. Open a new PowerShell window and download the model:

```powershell
ollama pull qwen2.5:1.5b
```

3. Test it:

```powershell
ollama run qwen2.5:1.5b
```

4. Exit the model chat with `/bye`.

5. Open this JARVIS configuration file:

```powershell
notepad "$HOME\.jarvis\config.json"
```

6. Change:

```json
"ollama_enabled": false
```

to:

```json
"ollama_enabled": true
```

Save the file, close JARVIS if it is running, and restart it:

```powershell
py main.py
```

Now try:

```text
ask Explain what an API is in simple terms.
```

Ollama must be running locally. The AI model only answers questions; it is deliberately not allowed to execute Windows actions.

## Memory and configuration locations

JARVIS creates these files after its first launch:

- `%USERPROFILE%\.jarvis\jarvis_memory.db` — saved notes
- `%USERPROFILE%\.jarvis\config.json` — settings and search folders

Memory is stored locally in SQLite. Back up the `.jarvis` folder if you want to preserve it.

## Troubleshooting

### `py` is not recognized
Install Python 3.11+ and reopen PowerShell. Check `python --version` as an alternative.

### VS Code does not launch
Open VS Code manually. Ensure its `code` command is available in PATH, then reopen PowerShell.

### File search is slow
The first version searches filenames recursively in three folders. Large folders can take time. Later we can add an indexed search service.

### Ollama is unavailable
Check:

```powershell
ollama list
```

Make sure the model is installed and Ollama is running.

## Safety

This starter does not delete files, execute arbitrary shell commands, or send files to a cloud service. Review any future automation tool before granting it additional permissions.
