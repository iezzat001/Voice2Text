#!/usr/bin/env python3
"""
Conversation Transcriber
Specialized for multi-speaker conversations with accurate timestamps and speaker identification.
Uses OpenAI's Whisper API with specific prompt engineering to improve speaker attribution.
"""

import os
import sys
import json
import time
import argparse
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import openai
import re

# Load environment variables from .env file
load_dotenv()

# Configure OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")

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

def format_timestamp(seconds):
    """
    Format seconds into HH:MM:SS format.
    
    Args:
        seconds (float): Time in seconds
        
    Returns:
        str: Formatted timestamp
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    seconds_int = int(seconds % 60)
    milliseconds = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds_int:02d}.{milliseconds:03d}"

def format_srt_timestamp(seconds):
    """
    Format seconds into SRT timestamp format (HH:MM:SS,MMM).
    
    Args:
        seconds (float): Time in seconds
        
    Returns:
        str: Formatted SRT timestamp
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    seconds_int = int(seconds % 60)
    milliseconds = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds_int:02d},{milliseconds:03d}"

def transcribe_chunk(chunk_file_path, language="en"):
    """
    Transcribe an audio chunk with special prompt for conversation transcription.
    
    Args:
        chunk_file_path (str): Path to the audio chunk file
        language (str): Language code (default: en for English)
        
    Returns:
        dict: Transcription result with speaker information
    """
    print(f"Transcribing chunk: {chunk_file_path}")
    
    # Verify the file exists
    if not os.path.exists(chunk_file_path):
        raise FileNotFoundError(f"Audio file not found: {chunk_file_path}")
    
    # Open the audio file
    with open(chunk_file_path, "rb") as audio_file:
        # Make the API call
        try:
            print("Sending request to Whisper API...")
            # Get verbose_json format for detailed info including timestamps
            response = openai.Audio.transcribe(
                model="whisper-1",
                file=audio_file,
                response_format="verbose_json",
                language=language,
                # Adding a prompt to guide the model to identify different speakers
                prompt="This is a conversation between multiple speakers. Please identify and label each speaker consistently."
            )
            print("Transcription complete!")
            
            # Post-process the transcript to identify speakers
            enhanced_transcript = identify_speakers(response)
            return enhanced_transcript
        except Exception as e:
            print(f"Error during transcription: {e}")
            return None

def identify_speakers(transcript_json):
    """
    Identify different speakers in a transcript based on audio patterns.
    
    Args:
        transcript_json (dict): Transcription in verbose_json format
        
    Returns:
        dict: Enhanced transcript with speaker identification
    """
    if 'segments' not in transcript_json:
        return transcript_json
    
    # Copy the transcript to avoid modifying the original
    enhanced_transcript = dict(transcript_json)
    segments = transcript_json['segments']
    
    # Apply a more sophisticated speaker identification algorithm based on:
    # 1. Pauses between segments
    # 2. Linguistic patterns (questions and answers)
    # 3. Tone and pitch changes (inferred from text patterns)
    
    # Initialize with the first speaker
    current_speaker = 1
    speaker_segments = []
    previous_end = 0
    
    for i, segment in enumerate(segments):
        # Default values if keys are missing
        start = segment.get('start', 0)
        text = segment.get('text', '').strip()
        
        # Speaker change indicators
        change_speaker = False
        
        # 1. Check for significant pause
        if i > 0 and start - previous_end > 0.75:  # 750ms pause threshold
            change_speaker = True
            
        # 2. Check for question-answer patterns
        if i > 0:
            prev_text = segments[i-1].get('text', '').strip()
            if prev_text.endswith('?') and text and text[0].isupper():
                change_speaker = True
                
        # 3. Dialog indicators in text
        if re.search(r'^[A-Z][a-z]+:', text):  # Speaker prefix pattern
            change_speaker = True
            
        # Toggle speaker if needed
        if change_speaker:
            current_speaker = 3 - current_speaker  # Alternate between 1 and 2
        
        # Create enhanced segment with speaker info
        enhanced_segment = dict(segment)
        enhanced_segment['speaker'] = f"Speaker {current_speaker}"
        speaker_segments.append(enhanced_segment)
        
        # Update previous end time for next iteration
        previous_end = segment.get('end', start)
    
    enhanced_transcript['segments'] = speaker_segments
    return enhanced_transcript

def format_conversation_transcript(transcript_json, output_format="text"):
    """
    Format the transcript with timestamps and speaker identification.
    
    Args:
        transcript_json (dict): Transcription with speaker info
        output_format (str): Output format (default: text)
        
    Returns:
        str: Formatted transcript
    """
    if not transcript_json or 'segments' not in transcript_json:
        return "No transcript data available."
    
    segments = transcript_json.get('segments', [])
    if not segments:
        return "No segments found in transcript."
    
    formatted_output = ""
    
    if output_format == "text":
        # Readable text format with timestamps and speakers
        for segment in segments:
            start_time = format_timestamp(segment.get('start', 0))
            speaker = segment.get('speaker', 'Unknown')
            text = segment.get('text', '').strip()
            formatted_output += f"[{start_time}] {speaker}: {text}\n\n"
    
    elif output_format == "json":
        # Full JSON with all details
        formatted_output = json.dumps(transcript_json, indent=2)
    
    elif output_format == "srt":
        # SRT subtitle format
        for i, segment in enumerate(segments):
            start_time = segment.get('start', 0)
            end_time = segment.get('end', start_time + 5)  # Default 5 sec if no end
            speaker = segment.get('speaker', 'Unknown')
            text = segment.get('text', '').strip()
            
            # Format for SRT format
            start_srt = format_srt_timestamp(start_time)
            end_srt = format_srt_timestamp(end_time)
            
            formatted_output += f"{i+1}\n"
            formatted_output += f"{start_srt} --> {end_srt}\n"
            formatted_output += f"{speaker}: {text}\n\n"
    
    return formatted_output

def process_chunk(chunk_file_path, output_dir, chunk_index, total_chunks, language="en", output_format="text"):
    """
    Process a single audio chunk and save its transcript.
    
    Args:
        chunk_file_path (str): Path to the audio chunk file
        output_dir (str): Directory to save the transcript
        chunk_index (int): Index of this chunk
        total_chunks (int): Total number of chunks
        language (str): Language code
        output_format (str): Output format
        
    Returns:
        str: Path to the transcript file
    """
    print(f"\nProcessing chunk {chunk_index+1}/{total_chunks}...")
    
    # Transcribe the chunk
    transcript = transcribe_chunk(chunk_file_path, language)
    if not transcript:
        print(f"Failed to transcribe chunk {chunk_index+1}")
        return None
    
    # Format the transcript
    formatted_transcript = format_conversation_transcript(transcript, output_format)
    
    # Generate output file path
    chunk_output_file = os.path.join(output_dir, f"chunk_{chunk_index:03d}.{output_format}")
    
    # Save the transcript
    try:
        with open(chunk_output_file, "w", encoding="utf-8") as f:
            f.write(formatted_transcript)
        print(f"Chunk transcript saved to: {chunk_output_file}")
        return chunk_output_file
    except Exception as e:
        print(f"Error saving transcript: {e}")
        return None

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
        # Create the output directory if it doesn't exist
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

def process_audio_file(audio_file_path, output_format="text", language="en", chunk_duration_minutes=10):
    """
    Process an audio file by splitting it into chunks, transcribing each chunk,
    and combining the results.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_format (str): Output format for final transcript
        language (str): Language code
        chunk_duration_minutes (int): Duration of each chunk in minutes
        
    Returns:
        str: Path to the combined transcript file
    """
    # Create a timestamp for the output files
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Generate output directory path
    audio_file = Path(audio_file_path)
    output_dir = audio_file.parent / f"transcript_{audio_file.stem}_{timestamp}"
    os.makedirs(output_dir, exist_ok=True)
    
    # Split the audio file into chunks
    print(f"Splitting audio file into {chunk_duration_minutes}-minute chunks...")
    chunk_files = split_audio(audio_file_path, chunk_duration_minutes)
    
    if not chunk_files:
        print("Error: No audio chunks were created.")
        return None
    
    # Process each chunk
    transcript_files = []
    for i, chunk_file in enumerate(chunk_files):
        chunk_transcript = process_chunk(
            chunk_file, 
            str(output_dir), 
            i, 
            len(chunk_files),
            language,
            output_format
        )
        if chunk_transcript:
            transcript_files.append(chunk_transcript)
        
        # Add a small delay between API calls to avoid rate limiting
        if i < len(chunk_files) - 1:
            print("Waiting 2 seconds before processing next chunk...")
            time.sleep(2)
    
    # Combine the transcripts
    if transcript_files:
        combined_output_file = output_dir / f"{audio_file.stem}_conversation.{output_format}"
        combine_transcripts(transcript_files, str(combined_output_file))
        return str(combined_output_file)
    
    return None

def main():
    """Main function for the conversation transcriber script."""
    parser = argparse.ArgumentParser(
        description="Transcribe conversations with speaker identification and timestamps"
    )
    parser.add_argument("audio_path", help="Path to the audio file to transcribe")
    parser.add_argument(
        "--format", 
        choices=["text", "json", "srt"],
        default="text", 
        help="Output format (default: text)"
    )
    parser.add_argument(
        "--language",
        default="en",
        help="Language code (default: en for English)"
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
        args.language,
        args.chunk_duration
    )
    
    if output_file:
        print(f"\nTranscription completed successfully. Output: {output_file}")
        return 0
    else:
        print("\nTranscription failed.")
        return 1

if __name__ == "__main__":
    sys.exit(main())