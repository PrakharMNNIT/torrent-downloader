#!/usr/bin/env python3

import os
import subprocess
import sys
from pathlib import Path
import shutil

def find_torrent_files(root_path):
    """Find all .torrent files recursively"""
    return list(Path(root_path).rglob("*.torrent"))

def download_torrents(torrent_files, download_dir="downloads"):
    """Download torrents with real-time progress using aria2c"""
    if not torrent_files:
        print("No torrents selected!")
        return

    # Create download directory
    os.makedirs(download_dir, exist_ok=True)

    # Prepare aria2c command with detailed output
    cmd = [
        "aria2c",
        "--input-file=-",
        "--dir=" + download_dir,
        "--seed-time=0",
        "--max-concurrent-downloads=3",
        "--summary-interval=1",      # Update summary every 1 second
        "--human-readable=true",     # Human readable file sizes
        "--download-result=full",    # Show full download results
        "--console-log-level=info",  # Show info level logs
        "--show-console-readout=true" # Show console readout
    ]

    # Format input for aria2c
    input_data = "\n".join(str(f.resolve()) for f in torrent_files)

    print(f"\nStarting download of {len(torrent_files)} files...")
    print("=" * 60)
    print("Download Directory:", os.path.abspath(download_dir))
    print("Files being downloaded:")
    for i, f in enumerate(torrent_files, 1):
        print(f"  {i}. {f.name}")
    print("=" * 60)
    print("Progress will appear below (Ctrl+C to cancel):\n")

    try:
        # Run aria2c with real-time output
        process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )

        # Stream output in real-time
        while True:
            output = process.stdout.readline()
            if output == '' and process.poll() is not None:
                break
            if output:
                print(output.strip())

        # Wait for completion
        process.wait()

        if process.returncode == 0:
            print("\n" + "=" * 60)
            print("✅ All downloads completed successfully!")
            print(f"📁 Files saved to: {os.path.abspath(download_dir)}")
            print("=" * 60)
        else:
            print(f"\n❌ aria2c exited with code {process.returncode}")

    except KeyboardInterrupt:
        print("\n⚠️  Download cancelled by user")
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        sys.exit(1)
    except FileNotFoundError:
        print("❌ Error: aria2c not found. Install it with: sudo apt install aria2")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Download error: {e}")

def main():
    # Check for aria2c installation
    if not shutil.which("aria2c"):
        print("❌ aria2c is required but not installed.")
        print("Install it with: sudo apt install aria2 (Ubuntu/Debian)")
        sys.exit(1)

    # Find torrent files
    root_path = "."
    torrent_files = find_torrent_files(root_path)

    if not torrent_files:
        print("📭 No .torrent files found in current directory tree.")
        return

    # Display files with numbers
    print("🔍 Found .torrent files:")
    for i, f in enumerate(torrent_files, 1):
        relative_path = f.relative_to(root_path) if f.is_relative_to(root_path) else f
        print(f" {i:2d}. {relative_path}")

    # Get user selection
    try:
        selections = input("\n🎯 Enter file numbers to download (e.g., 1,3-5): ").strip()
        if not selections:
            print("👋 No files selected.")
            return

        # Parse selections
        selected_indices = set()
        for part in selections.split(","):
            if "-" in part:
                start, end = map(int, part.split("-"))
                selected_indices.update(range(start, end + 1))
            else:
                selected_indices.add(int(part))

        # Validate selections
        invalid = [i for i in selected_indices if i < 1 or i > len(torrent_files)]
        if invalid:
            print(f"❌ Invalid selections: {invalid}")
            return

        # Get selected files
        selected_files = [torrent_files[i-1] for i in selected_indices]

        print(f"\n📥 Selected {len(selected_files)} files for download:")
        for f in selected_files:
            print(f"  • {f.name}")

        confirm = input("\n🚀 Start downloading? (y/N): ").lower()
        if confirm != 'y':
            print("👋 Download cancelled.")
            return

        # Start downloads with progress
        download_torrents(selected_files)

    except KeyboardInterrupt:
        print("\n👋 Operation cancelled.")
    except ValueError as e:
        print(f"❌ Invalid input: {e}")

if __name__ == "__main__":
    main()
