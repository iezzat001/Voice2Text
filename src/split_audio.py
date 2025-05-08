#!/usr/bin/env python3
"""
Split Audio File
A simple script that divides an audio file into three equal chunks.
"""

import os
import sys
import argparse
from pathlib import Path
from pydub import AudioSegment

def split_audio_into_thirds(audio_file_path, output_dir=None):
    """
    Split an audio file into three equal parts.
    
    Args:
        audio_file_path (str): Path to the audio file
        output_dir (str): Directory to save the split audio files
        
    Returns:
        list: List of paths to the split audio files
    """
    print(f"Loading audio file: {audio_file_path}")
    
    # Create output directory
    audio_file = Path(audio_file_path)
    if output_dir:
        output_path = Path(output_dir)
    else:
        output_path = audio_file.parent / f"{audio_file.stem}_parts"
    
    os.makedirs(output_path, exist_ok=True)
    
    # Load the audio file
    audio = AudioSegment.from_file(audio_file_path)
    
    # Get the total duration
    total_duration = len(audio)
    print(f"Total audio duration: {total_duration/1000:.2f} seconds ({total_duration/60000:.2f} minutes)")
    
    # Calculate the duration of each part
    part_duration = total_duration // 3
    
    # Split the audio
    output_files = []
    for i in range(3):
        # Calculate start and end times
        start_time = i * part_duration
        end_time = (i + 1) * part_duration if i < 2 else total_duration  # Ensure the last part includes any remainder
        
        # Extract the part
        part = audio[start_time:end_time]
        
        # Calculate duration of this part
        part_duration_sec = len(part) / 1000
        part_duration_min = part_duration_sec / 60
        
        # Save the part
        output_file = output_path / f"{audio_file.stem}_part{i+1}.{audio_file.suffix}"
        part.export(str(output_file), format=audio_file.suffix.replace('.', ''))
        
        print(f"Part {i+1}: {part_duration_sec:.2f} seconds ({part_duration_min:.2f} minutes) saved to {output_file}")
        output_files.append(str(output_file))
    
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
