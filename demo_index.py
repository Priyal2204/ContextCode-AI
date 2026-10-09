"""
Quick script to index the demo repo via the API.
Run AFTER starting the backend with: python -m uvicorn backend.main:app --reload
"""
import os
import sys
import time
import json
from pathlib import Path

try:
    import httpx
except ImportError:
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "httpx"], check=True)
    import httpx

DEMO_REPO = str(Path(__file__).parent / "demo_repo")
API = "http://localhost:8000/api"


def main():
    print("ContextCode AI — Demo Repo Indexer")
    print(f"Repo path: {DEMO_REPO}\n")

    # Start indexing
    try:
        r = httpx.post(f"{API}/index", json={"repo_path": DEMO_REPO}, timeout=10)
        if r.status_code == 200:
            print("Indexing started!")
        elif r.status_code == 409:
            print("Indexing already in progress...")
        else:
            print(f"Error: {r.text}")
            return
    except Exception as e:
        print(f"Cannot connect to backend: {e}")
        print("Make sure the backend is running: python -m uvicorn backend.main:app --reload")
        return

    # Poll until done
    print("Progress: ", end="", flush=True)
    while True:
        time.sleep(2)
        try:
            r = httpx.get(f"{API}/index/status", timeout=5)
            status = r.json()
            state = status["state"]
            pct = status.get("progress_pct", 0)
            print(f"\r  {state} ({pct}%) — {status.get('current_file', '')}      ", end="", flush=True)
            if state == "done":
                print()
                print(f"\n✓ Indexed successfully!")
                print(f"  Files:     {status['total_files']}")
                print(f"  Functions: {status['total_functions']}")
                print(f"  Chunks:    {status['total_chunks']}")
                print(f"  Commits:   {status['total_commits']}")
                print(f"\nOpen http://localhost:5173 in your browser to start analyzing!")
                break
            elif state == "error":
                print()
                print(f"\n✗ Error: {status.get('error')}")
                break
        except Exception as e:
            print(f"\nPolling error: {e}")
            break


if __name__ == "__main__":
    main()
