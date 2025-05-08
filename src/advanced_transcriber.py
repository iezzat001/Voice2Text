#!/usr/bin/env python3
"""
Advanced Audio Transcriber
Transcribes audio files with accurate timestamps and speaker identification using OpenAI's Whisper API.
Additional post-processing is performed to improve speaker identification and handling of different languages.
"""

import os
import sys
import json
import time
import argparse
import subprocess
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import openai
import re

# Load environment variables from .env file
load_dotenv()

# Configure OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")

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

def transcribe_audio(audio_file_path, output_format="verbose_json", language="en"):
    """
    Transcribe an audio file using OpenAI's Whisper API.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_format (str): Output format (default: verbose_json)
        language (str): Language code (default: en for English)
        
    Returns:
        dict or str: Transcription result
    """
    print(f"Transcribing file: {audio_file_path} (Language: {language})")
    
    # Verify the file exists
    if not os.path.exists(audio_file_path):
        raise FileNotFoundError(f"Audio file not found: {audio_file_path}")
    
    # Open the audio file
    with open(audio_file_path, "rb") as audio_file:
        # Make the API call
        try:
            print("Sending request to Whisper API...")
            # For verbose_json format, we get detailed info including timestamps
            transcript = openai.Audio.transcribe(
                model="whisper-1",
                file=audio_file,
                response_format=output_format,
                language=language
            )
            print("Transcription complete!")
            return transcript
        except Exception as e:
            print(f"Error during transcription: {e}")
            return None

def improve_speaker_identification(transcript_json):
    """
    Enhanced speaker identification based on multiple patterns.
    
    Args:
        transcript_json (dict): Transcription in verbose_json format
        
    Returns:
        dict: Same transcript with improved speaker labels
    """
    if 'segments' not in transcript_json:
        return transcript_json
    
    # Copy the transcript to avoid modifying the original
    enhanced_transcript = dict(transcript_json)
    segments = transcript_json['segments']
    
    # Extract features for each segment
    for i, segment in enumerate(segments):
        segment['index'] = i
        
        # Calculate pause before this segment
        if i > 0:
            segment['pause_before'] = segment.get('start', 0) - segments[i-1].get('end', 0)
        else:
            segment['pause_before'] = 0
            
        # Text features - questions, exclamations, etc.
        text = segment.get('text', '').strip()
        segment['is_question'] = text.endswith('?')
        segment['is_exclamation'] = text.endswith('!')
        segment['starts_uppercase'] = bool(text and text[0].isupper())
        
        # Check for common dialog patterns
        segment['has_quotation'] = '"' in text or "'" in text
        segment['has_speaker_prefix'] = bool(re.match(r'^[A-Z][a-z]+:', text))  # e.g. "John: Hello"
    
    # Apply a more sophisticated speaker identification algorithm
    current_speaker = 1
    speaker_segments = []
    
    for i, segment in enumerate(segments):
        # Speaker change detection based on multiple factors
        if i > 0:
            prev_segment = segments[i-1]
            
            # Significant pause suggests speaker change
            if segment['pause_before'] > 1.0:
                current_speaker = 3 - current_speaker  # Toggle between 1 and 2
                
            # Question followed by response
            elif prev_segment['is_question'] and segment['starts_uppercase']:
                current_speaker = 3 - current_speaker
                
            # Dialog markers
            elif segment['has_speaker_prefix'] or segment['has_quotation']:
                if prev_segment['has_speaker_prefix'] != segment['has_speaker_prefix']:
                    current_speaker = 3 - current_speaker
        
        # Create enhanced segment with speaker info
        enhanced_segment = dict(segment)
        enhanced_segment['speaker'] = f"Speaker {current_speaker}"
        speaker_segments.append(enhanced_segment)
    
    enhanced_transcript['segments'] = speaker_segments
    return enhanced_transcript

def format_transcript_with_speakers(transcript_json, output_format="text"):
    """
    Format the transcript with timestamps and speaker identification.
    
    Args:
        transcript_json (dict): Transcription with speaker info
        output_format (str): Output format (default: text)
        
    Returns:
        str: Formatted transcript
    """
    if 'segments' not in transcript_json:
        if isinstance(transcript_json, str):
            return transcript_json
        elif isinstance(transcript_json, dict) and 'text' in transcript_json:
            return transcript_json['text']
        return str(transcript_json)
    
    formatted_output = ""
    
    if output_format == "text":
        # Create a clear text format with timestamps and speakers
        for segment in transcript_json['segments']:
            start_time = format_timestamp(segment.get('start', 0))
            speaker = segment.get('speaker', 'Unknown')
            text = segment.get('text', '').strip()
            formatted_output += f"[{start_time}] {speaker}: {text}\n\n"
    
    elif output_format == "json":
        # Return the enhanced JSON
        formatted_output = json.dumps(transcript_json, indent=2)
    
    elif output_format == "srt":
        # Create SRT format with speaker prefixes
        for i, segment in enumerate(transcript_json['segments']):
            start_time = segment.get('start', 0)
            end_time = segment.get('end', start_time + 5)  # Default 5 sec if no end
            speaker = segment.get('speaker', 'Unknown')
            text = segment.get('text', '').strip()
            
            # Format for SRT (subtitle) format
            start_srt = format_srt_timestamp(start_time)
            end_srt = format_srt_timestamp(end_time)
            
            formatted_output += f"{i+1}\n"
            formatted_output += f"{start_srt} --> {end_srt}\n"
            formatted_output += f"{speaker}: {text}\n\n"
    
    return formatted_output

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

def process_audio_file(audio_file_path, output_format="text", language="en"):
    """
    Process an audio file for advanced transcription.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_format (str): Output format for final transcript
        language (str): Language code (e.g., 'en', 'fr', 'de')
        
    Returns:
        str: Path to the output file
    """
    # Create a timestamp for the output files
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Generate output file path
    audio_file = Path(audio_file_path)
    output_dir = audio_file.parent
    output_file = output_dir / f"{audio_file.stem}_advanced_{timestamp}.{output_format}"
    
    # Transcribe the audio
    transcript = transcribe_audio(audio_file_path, "verbose_json", language)
    if not transcript:
        print("Transcription failed.")
        return None
    
    # Enhance the transcript with improved speaker identification
    enhanced_transcript = improve_speaker_identification(transcript)
    
    # Format the transcript
    formatted_transcript = format_transcript_with_speakers(enhanced_transcript, output_format)
    
    # Save the transcript
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(formatted_transcript)
    
    print(f"Advanced transcript saved to: {output_file}")
    return str(output_file)

def main():
    """Main function for the advanced transcriber script."""
    parser = argparse.ArgumentParser(
        description="Advanced audio transcription with accurate timestamps and speaker identification"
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
    
    args = parser.parse_args()
    
    # Verify API key
    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OpenAI API key not found. Please set the OPENAI_API_KEY environment variable.")
        return 1
    
    # Process the audio file
    output_file = process_audio_file(args.audio_path, args.format, args.language)
    
    if output_file:
        print(f"\nTranscription completed successfully. Output: {output_file}")
        return 0
    else:
        print("\nTranscription failed.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
