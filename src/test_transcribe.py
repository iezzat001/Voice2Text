#!/usr/bin/env python3
"""
Test Transcription Script
A simple script to test transcribing audio using OpenAI's Whisper API.
"""

import os
import sys
import argparse
from dotenv import load_dotenv
import openai

# Load environment variables from .env file
load_dotenv()

# Configure OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")

def transcribe_audio(audio_file_path, output_file_path, output_format="text"):
    """
    Transcribe an audio file using OpenAI's Whisper API.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_file_path (str): Path to save the transcript
        output_format (str): Output format (default: text)
        
    Returns:
        bool: True if successful, False otherwise
    """
    print(f"Transcribing file: {audio_file_path}")
    
    # Verify the file exists
    if not os.path.exists(audio_file_path):
        print(f"Error: Audio file not found: {audio_file_path}")
        return False
    
    # Verify API key
    if not openai.api_key:
        print("Error: OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")
        return False
    
    # Open the audio file
    with open(audio_file_path, "rb") as audio_file:
        try:
            # Make the API call
            print("Sending request to Whisper API...")
            transcript = openai.Audio.transcribe(
                model="whisper-1",
                file=audio_file,
                response_format=output_format
            )
            print("Transcription complete!")
            
            # Save the transcript
            with open(output_file_path, "w", encoding="utf-8") as f:
                if isinstance(transcript, dict):
                    # JSON response
                    f.write(transcript.get("text", ""))
                elif isinstance(transcript, str):
                    # Text response
                    f.write(transcript)
                else:
                    # Other response types
                    f.write(str(transcript))
            
            print(f"Transcript saved to: {output_file_path}")
            return True
        except Exception as e:
            print(f"Error during transcription: {e}")
            return False

def main():
    """Main function for the test transcriber script."""
    parser = argparse.ArgumentParser(
        description="Test transcribing audio using OpenAI's Whisper API"
    )
    parser.add_argument("audio_path", help="Path to the audio file to transcribe")
    parser.add_argument("output_path", help="Path to save the transcript")
    parser.add_argument(
        "--format", 
        choices=["text", "json", "verbose_json", "srt", "vtt"],
        default="text", 
        help="Output format (default: text)"
    )
    
    args = parser.parse_args()
    
    # Transcribe the audio
    if transcribe_audio(args.audio_path, args.output_path, args.format):
        print("\nTranscription completed successfully.")
        return 0
    else:
        print("\nTranscription failed.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
