#!/usr/bin/env python3
"""
Split Audio File using FFmpeg
A simple script that divides an audio file into three equal chunks using FFmpeg.
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path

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

def split_audio_into_thirds(audio_file_path, output_dir=None):
    """
    Split an audio file into three equal parts using FFmpeg.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_dir (str): Directory to save the split audio files
        
    Returns:
        list: List of paths to the split audio files
    """
    print(f"Analyzing audio file: {audio_file_path}")
    
    # Create output directory
    audio_file = Path(audio_file_path)
    if output_dir:
        output_path = Path(output_dir)
    else:
        output_path = audio_file.parent / f"{audio_file.stem}_parts"
    
    os.makedirs(output_path, exist_ok=True)
    
    # Get the total duration
    total_duration = get_audio_duration(audio_file_path)
    if total_duration <= 0:
        print("Error: Unable to determine audio duration.")
        return []
    
    print(f"Total audio duration: {total_duration:.2f} seconds ({total_duration/60:.2f} minutes)")
    
    # Calculate the duration of each part
    part_duration = total_duration / 3
    
    # Split the audio
    output_files = []
    for i in range(3):
        # Calculate start time
        start_time = i * part_duration
        
        # Calculate duration for this part (for the last part, ensure we get to the end)
        if i < 2:
            duration = part_duration
        else:
            duration = total_duration - (2 * part_duration)
        
        # Determine file extension (keep the same as input file)
        file_ext = audio_file.suffix
        if not file_ext:
            file_ext = ".mp3"  # Default to mp3 if no extension
        
        # Create output file path
        output_file = output_path / f"{audio_file.stem}_part{i+1}{file_ext}"
        
        # Use FFmpeg to extract the part
        try:
            subprocess.run(
                [
                    'ffmpeg',
                    '-i', str(audio_file),
                    '-ss', str(start_time),
                    '-t', str(duration),
                    '-acodec', 'copy',  # Copy audio codec to avoid re-encoding
                    '-y',  # Overwrite output files
                    str(output_file)
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # Verify the file was created
            if output_file.exists():
                part_duration_sec = get_audio_duration(str(output_file))
                part_duration_min = part_duration_sec / 60
                
                print(f"Part {i+1}: {part_duration_sec:.2f} seconds ({part_duration_min:.2f} minutes) saved to {output_file}")
                output_files.append(str(output_file))
            else:
                print(f"Error: Failed to create part {i+1}")
                
        except Exception as e:
            print(f"Error creating part {i+1}: {e}")
    
    return output_files

def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Split an audio file into three equal parts")
    parser.add_argument("audio_path", help="Path to the audio file to split")
    parser.add_argument("--output-dir", help="Directory to save the split audio files")
    
    args = parser.parse_args()
    
    # Verify the file exists
    if not os.path.exists(args.audio_path):
        print(f"Error: Audio file not found: {args.audio_path}")
        return 1
    
    # Split the audio
    output_files = split_audio_into_thirds(args.audio_path, args.output_dir)
    
    if output_files:
        print(f"\nSplitting completed successfully. Output files:")
        for file in output_files:
            print(f"- {file}")
        return 0
    else:
        print("\nSplitting failed.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
