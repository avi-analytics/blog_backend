import os
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
repo_root_str = str(repo_root)
if repo_root_str not in sys.path:
    sys.path.append(repo_root_str)

src_path = str(repo_root / "src")
if src_path not in sys.path:
    sys.path.append(src_path)

import uvicorn
from temperature_dashboard.api import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    print(f"Heat API starting at http://localhost:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
