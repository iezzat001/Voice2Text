#!/usr/bin/env python3
"""
Chunked Audio Transcriber
Splits large audio files into smaller chunks, transcribes each chunk using OpenAI's Whisper API,
and then combines the results into a single output file.
"""

import os
import sys
import time
import tempfile
import argparse
import subprocess
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import openai

# Load environment variables from .env file
load_dotenv()

# Configure OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")

def get_audio_duration(audio_file_path):
    """
    Get the duration of an audio file in seconds using ffmpeg.
    
    Args:
        audio_file_path (str): Path to the audio file
        
    Returns:
        float: Duration of the audio file in seconds
    """
    try:
        result = subprocess.run(
            [
                'ffprobe', 
                '-v', 'error', 
                '-show_entries', 'format=duration', 
                '-of', 'default=noprint_wrappers=1:nokey=1', 
                audio_file_path
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        return float(result.stdout.strip())
    except Exception as e:
        print(f"Error getting audio duration: {e}")
        return 0

def split_audio(audio_file_path, chunk_duration_minutes=10):
    """
    Split a large audio file into smaller chunks using ffmpeg.
    
    Args:
        audio_file_path (str): Path to the audio file
        chunk_duration_minutes (int): Duration of each chunk in minutes
        
    Returns:
        list: List of temporary file paths containing the audio chunks
    """
    # Get duration in seconds
    duration = get_audio_duration(audio_file_path)
    if duration <= 0:
        print("Could not determine audio duration")
        return []
    
    # Convert chunk duration to seconds
    chunk_duration_seconds = chunk_duration_minutes * 60
    
    print(f"Total audio duration: {duration:.2f} seconds ({duration/60:.2f} minutes)")
    
    # Calculate number of chunks
    num_chunks = int((duration + chunk_duration_seconds - 1) // chunk_duration_seconds)  # Ceiling division
    print(f"Splitting into {num_chunks} chunks of {chunk_duration_minutes} minutes each")
    
    # Create a list to store the temporary file paths
    temp_files = []
    
    # Create a temporary directory to store the audio chunks
    temp_dir = tempfile.mkdtemp()
    
    # Split the audio file into chunks
    for i in range(num_chunks):
        # Calculate the start time for this chunk
        start_time = i * chunk_duration_seconds
        
        # Create output file path
        output_file = os.path.join(temp_dir, f"chunk_{i:03d}.mp3")
        
        # Use ffmpeg to extract the chunk
        try:
            subprocess.run(
                [
                    'ffmpeg',
                    '-i', audio_file_path,
                    '-ss', str(start_time),
                    '-t', str(chunk_duration_seconds),
                    '-acodec', 'libmp3lame',
                    '-q:a', '4',
                    output_file
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            temp_files.append(output_file)
            print(f"Exported chunk {i+1}/{num_chunks}: {output_file}")
        except Exception as e:
            print(f"Error splitting audio at chunk {i+1}: {e}")
    
    return temp_files

def transcribe_chunk(chunk_file_path, output_format="text"):
    """
    Transcribe an audio chunk using OpenAI's Whisper API.
    
    Args:
        chunk_file_path (str): Path to the audio chunk file
        output_format (str): Output format (default: text)
        
    Returns:
        str: Transcription result
    """
    print(f"Transcribing chunk: {chunk_file_path}")
    
    # Verify the API key is available
    if not openai.api_key:
        raise ValueError("OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")
    
    # Open the audio file
    with open(chunk_file_path, "rb") as audio_file:
        # Make the API call
        try:
            # Start the transcription process
            print("Sending request to Whisper API...")
            transcript = openai.Audio.transcribe(
                model="whisper-1",
                file=audio_file,
                response_format=output_format
            )
            print("Transcription complete!")
            return transcript
        except Exception as e:
            print(f"Error during transcription: {e}")
            return None

def save_transcript(transcript, output_file_path):
    """
    Save a transcript to a file.
    
    Args:
        transcript: Transcription result
        output_file_path (str): Path to save the transcript
        
    Returns:
        bool: True if successful, False otherwise
    """
    if transcript is None:
        return False
    
    try:
        # Ensure the directory exists
        os.makedirs(os.path.dirname(output_file_path), exist_ok=True)
        
        # Write the transcript to the file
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
        print(f"Error saving transcript: {e}")
        return False

def combine_transcripts(transcript_files, output_file_path):
    """
    Combine multiple transcript files into a single file.
    
    Args:
        transcript_files (list): List of transcript file paths
        output_file_path (str): Path to save the combined transcript
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Ensure the directory exists
        os.makedirs(os.path.dirname(output_file_path), exist_ok=True)
        
        # Combine the transcripts
        with open(output_file_path, "w", encoding="utf-8") as out_file:
            for i, transcript_file in enumerate(transcript_files):
                # Write a header for each chunk
                out_file.write(f"\n--- Chunk {i+1}/{len(transcript_files)} ---\n\n")
                
                # Copy the content of the transcript file
                with open(transcript_file, "r", encoding="utf-8") as in_file:
                    out_file.write(in_file.read())
                
                # Add a separator
                out_file.write("\n\n")
        
        print(f"Combined transcript saved to: {output_file_path}")
        return True
    except Exception as e:
        print(f"Error combining transcripts: {e}")
        return False

def process_audio_file(audio_file_path, output_format="text", chunk_duration_minutes=10):
    """
    Process an audio file by splitting it into chunks, transcribing each chunk,
    and combining the results.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_format (str): Output format (default: text)
        chunk_duration_minutes (int): Duration of each chunk in minutes (default: 10)
        
    Returns:
        str: Path to the combined transcript file
    """
    # Create a timestamp for the output files
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create a directory for the output files
    audio_file = Path(audio_file_path)
    output_dir = audio_file.parent / f"transcript_{audio_file.stem}_{timestamp}"
    os.makedirs(output_dir, exist_ok=True)
    
    # Split the audio file into chunks
    print(f"Splitting audio file into {chunk_duration_minutes}-minute chunks...")
    chunk_files = split_audio(audio_file_path, chunk_duration_minutes)
    
    if not chunk_files:
        print("Error: No audio chunks were created.")
        return None
    
    # Transcribe each chunk
    transcript_files = []
    for i, chunk_file in enumerate(chunk_files):
        print(f"\nProcessing chunk {i+1}/{len(chunk_files)}")
        
        # Generate output file path for this chunk
        chunk_output_file = output_dir / f"chunk_{i:03d}.txt"
        
        # Transcribe the chunk
        transcript = transcribe_chunk(chunk_file, output_format)
        
        # Save the transcript
        if save_transcript(transcript, str(chunk_output_file)):
            transcript_files.append(str(chunk_output_file))
        
        # Add a small delay between API calls to avoid rate limiting
        if i < len(chunk_files) - 1:
            print("Waiting 2 seconds before processing next chunk...")
            time.sleep(2)
    
    # Combine the transcripts
    if transcript_files:
        combined_output_file = output_dir / f"{audio_file.stem}_transcript.txt"
        combine_transcripts(transcript_files, str(combined_output_file))
        return str(combined_output_file)
    
    return None

def main():
    """Main function for the chunked transcriber script."""
    parser = argparse.ArgumentParser(
        description="Split and transcribe large audio files using OpenAI's Whisper API"
    )
    parser.add_argument("audio_path", help="Path to the audio file to transcribe")
    parser.add_argument(
        "--format", 
        choices=["text", "json", "verbose_json", "srt", "vtt"],
        default="text", 
        help="Output format (default: text)"
    )
    parser.add_argument(
        "--chunk-duration", 
        type=int, 
        default=10,
        help="Duration of each chunk in minutes (default: 10)"
    )
    
    args = parser.parse_args()
    
    # Verify API key
    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")
        return 1
    
    # Verify ffmpeg is installed
    try:
        subprocess.run(['ffmpeg', '-version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception:
        print("Error: ffmpeg is not installed or not in PATH. Please install ffmpeg.")
        return 1
    
    # Process the audio file
    output_file = process_audio_file(
        args.audio_path,
        args.format,
        args.chunk_duration
    )
    
    if output_file:
        print(f"\nTranscription completed successfully. Final output: {output_file}")
        return 0
    else:
        print("\nTranscription failed.")
        return 1

if __name__ == "__main__":
    sys.exit(main())

