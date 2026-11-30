import sys

from app_anything.adapters.mcp.protocol import serve_stdio
from app_anything.adapters.mcp.tools import mcp_tools


def main() -> int:
    serve_stdio(mcp_tools())
    return 0


if __name__ == "__main__":
    sys.exit(main())
