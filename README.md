# Voice2Text

A Python application that uses OpenAI's Whisper API to convert audio files into text transcripts with speaker identification and timestamps.

## Features

- Transcribe individual audio files with customizable output formats
- Process large audio files by splitting them into manageable chunks
- Support for various audio formats (mp3, wav, mp4, m4a, webm, etc.)
- Multiple output formats (plain text, JSON, SRT, VTT)
- Speaker identification and timestamped transcripts
- Split audio files into equal parts

## Prerequisites

- Python 3.7 or higher
- OpenAI API key
- FFmpeg (for audio processing)

## Installation

1. Clone this repository
```bash
git clone https://github.com/YOUR_USERNAME/Voice2Text.git
cd Voice2Text
```

2. Create a virtual environment and install dependencies
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. Create a `.env` file with your OpenAI API key
```
OPENAI_API_KEY=your_api_key_here
```

## Usage

### Transcribing a Single File

```bash
python src/whisper_transcriber.py path/to/audio/file.mp3
```

Options:
- `--format`: Output format (text, json, verbose_json, srt, vtt)
- `--output-dir`: Directory to save the transcript

### Processing Large Audio Files with Speaker Identification

```bash
python src/conversation_transcriber.py path/to/audio/file.mp3
```

Options:
- `--format`: Output format (text, json, srt)
- `--language`: Language code (e.g., en, fr, de)
- `--chunk-duration`: Duration of each chunk in minutes (default: 10)

### Splitting Audio into Three Equal Parts

```bash
python src/ffmpeg_split_audio.py path/to/audio/file.mp3
```

Options:
- `--output-dir`: Directory to save the split audio files

## Examples

Transcribe an audio file with speaker identification:
```bash
python src/conversation_transcriber.py audio_samples/meeting.mp3 --format text --language en
```

Split an audio file into three equal parts:
```bash
python src/ffmpeg_split_audio.py audio_samples/long_recording.mp3
```

## Output Formats

- `text`: Plain text transcript with timestamps and speaker labels
- `json`: Structured data with all metadata
- `srt`: SubRip subtitle format with timestamps and speakers

## Notes

- The Whisper API is a paid service. Check OpenAI's pricing for details.
- Large audio files may take longer to process.
- The quality of transcription depends on audio clarity and the Whisper model version.

## License

MIT
