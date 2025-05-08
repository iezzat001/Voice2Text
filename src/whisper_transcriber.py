#!/usr/bin/env python3
"""
Whisper API Transcriber
A script that uses OpenAI's Whisper API to transcribe audio files to text.
"""

import os
import argparse
import json
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import openai

# Load environment variables from .env file
load_dotenv()

# Configure OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")

def transcribe_audio(audio_file_path, output_format="text"):
    """
    Transcribe an audio file using OpenAI's Whisper API.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_format (str): Output format ("text", "json", "verbose_json", "srt", or "vtt")
        
    Returns:
        str: Transcription result
    """
    # Verify the file exists
    if not os.path.exists(audio_file_path):
        raise FileNotFoundError(f"Audio file not found: {audio_file_path}")
    
    print(f"Transcribing file: {audio_file_path}")
    
    # Open the audio file
    with open(audio_file_path, "rb") as audio_file:
        # Make the API call
        try:
            transcript = openai.Audio.transcribe(
                model="whisper-1",
                file=audio_file,
                response_format=output_format
            )
            return transcript
        except Exception as e:
            print(f"Error during transcription: {e}")
            return None

def save_transcript(transcript, audio_file_path, output_format="text", output_dir=None):
    """
    Save the transcript to a file.
    
    Args:
        transcript: Transcription result
        audio_file_path (str): Original audio file path
        output_format (str): Output format
        output_dir (str): Output directory (default is None - same as input)
        
    Returns:
        str: Path to the saved transcript file
    """
    # Get the base filename without extension
    audio_file = Path(audio_file_path)
    base_name = audio_file.stem
    
    # Determine output directory
    if output_dir:
        output_path = Path(output_dir)
    else:
        output_path = audio_file.parent
        
    # Create output directory if it doesn't exist
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Generate timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Determine file extension based on output format
    if output_format == "json" or output_format == "verbose_json":
        file_ext = "json"
    elif output_format == "srt":
        file_ext = "srt"
    elif output_format == "vtt":
        file_ext = "vtt"
    else:
        file_ext = "txt"
    
    # Create output file path
    output_file = output_path / f"{base_name}_{timestamp}.{file_ext}"
    
    # Save the transcript
    with open(output_file, "w", encoding="utf-8") as f:
        if output_format == "json" or output_format == "verbose_json":
            json.dump(transcript, f, indent=2)
        else:
            f.write(transcript)
    
    return str(output_file)

def main():
    """Main function for the transcriber script."""
    # Set up argument parser
    parser = argparse.ArgumentParser(description="Transcribe audio files using OpenAI's Whisper API")
    parser.add_argument("audio_path", help="Path to the audio file to transcribe")
    parser.add_argument("--format", choices=["text", "json", "verbose_json", "srt", "vtt"], 
                        default="text", help="Output format (default: text)")
    parser.add_argument("--output-dir", help="Directory to save the transcript (default: same as input)")
    
    # Parse arguments
    args = parser.parse_args()
    
    # Verify API key
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Error: OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")
        return
    
    # Transcribe audio
    transcript = transcribe_audio(args.audio_path, args.format)
    
    if transcript:
        # Save transcript
        output_path = save_transcript(transcript, args.audio_path, args.format, args.output_dir)
        print(f"Transcription saved to: {output_path}")
    else:
        print("Transcription failed.")

if __name__ == "__main__":
    main()
