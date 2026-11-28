import uvicorn
import argparse

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='FoliaTrace Evidence Desk — local research application')
    parser.add_argument('--port', type=int, default=8010)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Port must be between 1024 and 65535')
    uvicorn.run("src.api.app:app", host="127.0.0.1", port=args.port)
