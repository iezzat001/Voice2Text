#!/usr/bin/env python3
"""
Batch Audio Transcription Script
Processes multiple audio files in a directory and transcribes them using the Whisper API.
"""

import os
import argparse
import glob
from pathlib import Path
from whisper_transcriber import transcribe_audio, save_transcript

def process_directory(input_dir, output_dir=None, output_format="text", extensions=None):
    """
    Process all audio files in a directory.
    
    Args:
        input_dir (str): Directory containing audio files
        output_dir (str): Directory to save transcripts (default: same as input)
        output_format (str): Output format
        extensions (list): List of file extensions to process
        
    Returns:
        int: Number of files successfully processed
    """
    if extensions is None:
        extensions = ["mp3", "mp4", "wav", "m4a", "webm", "mpga", "mpeg"]
    
    input_path = Path(input_dir)
    
    # Verify input directory exists
    if not input_path.exists() or not input_path.is_dir():
        print(f"Error: Input directory not found: {input_dir}")
        return 0
    
    # Get all audio files
    audio_files = []
    for ext in extensions:
        audio_files.extend(list(input_path.glob(f"*.{ext}")))
    
    if not audio_files:
        print(f"No audio files found in {input_dir} with extensions: {extensions}")
        return 0
    
    print(f"Found {len(audio_files)} audio files to process.")
    
    # Process each file
    successful = 0
    for audio_file in audio_files:
        print(f"\nProcessing {audio_file.name}...")
        transcript = transcribe_audio(str(audio_file), output_format)
        
        if transcript:
            output_path = save_transcript(transcript, str(audio_file), output_format, output_dir)
            print(f"Saved transcript to: {output_path}")
            successful += 1
        else:
            print(f"Failed to transcribe: {audio_file.name}")
    
    return successful

def main():
    """Main function for batch processing."""
    parser = argparse.ArgumentParser(description="Batch transcribe audio files using OpenAI's Whisper API")
    parser.add_argument("input_dir", help="Directory containing audio files to transcribe")
    parser.add_argument("--output-dir", help="Directory to save transcripts (default: same as input)")
    parser.add_argument("--format", choices=["text", "json", "verbose_json", "srt", "vtt"], 
                        default="text", help="Output format (default: text)")
    parser.add_argument("--extensions", nargs="+", 
                        default=["mp3", "mp4", "wav", "m4a", "webm", "mpga", "mpeg"],
                        help="Audio file extensions to process (default: mp3 mp4 wav m4a webm mpga mpeg)")
    
    args = parser.parse_args()
    
    # Process the directory
    successful = process_directory(
        args.input_dir, 
        args.output_dir, 
        args.format, 
        args.extensions
    )
    
    print(f"\nProcessing complete. Successfully transcribed {successful} files.")

if __name__ == "__main__":
    main()
