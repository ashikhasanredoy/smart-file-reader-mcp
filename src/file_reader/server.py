"""Entry point and server instantiation for Smart File Reader MCP Server.

Initializes FastMCP, configures logging, binds tools, resources, and prompts,
and runs the stdio transport protocol.
"""

import logging
import sys

from mcp.server.fastmcp import FastMCP

from file_reader.config import settings
from file_reader.prompts import register_prompts
from file_reader.resources import register_resources
from file_reader.tools import register_tools


def setup_logging() -> None:
    """Configure server logging directed to stderr to avoid polluting stdout stdio protocol."""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stderr,
    )


def create_server() -> FastMCP:
    """Create and configure the FastMCP server instance."""
    setup_logging()
    logger = logging.getLogger("smart-file-reader")
    logger.info("Initializing Smart File Reader MCP Server...")

    # Ensure configured allowed roots exist or log warning
    for root in settings.allowed_roots:
        if not root.exists():
            logger.warning(
                "Configured root directory '%s' does not exist yet. Creating it...", root
            )
            try:
                root.mkdir(parents=True, exist_ok=True)
            except OSError as err:
                logger.error("Failed to create root directory '%s': %s", root, err)
        else:
            logger.info("Monitoring allowed root: %s", root)

    mcp = FastMCP(
        name="Smart File Reader",
        host=settings.host,
        port=settings.port,
        dependencies=["pydantic", "pydantic-settings", "python-dotenv", "pypdf"],
    )

    # Register modular components
    register_tools(mcp)
    register_resources(mcp)
    register_prompts(mcp)

    logger.info("Server configured successfully with 10 tools, 3 resources, and 2 prompts.")
    return mcp


# Server singleton
server = create_server()


def main() -> None:
    """CLI entry point to run the server over stdio, sse, or streamable-http."""
    logger = logging.getLogger("smart-file-reader")
    if settings.mcp_transport != "stdio":
        logger.info(
            "Starting remote MCP server (%s) on %s:%s",
            settings.mcp_transport,
            settings.host,
            settings.port,
        )
    server.run(transport=settings.mcp_transport)


if __name__ == "__main__":
    main()
