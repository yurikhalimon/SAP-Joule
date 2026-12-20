from sap_cloud_sdk.aicore import set_aicore_config

set_aicore_config()

import logging
import os

import click
import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill
from sap_cloud_sdk import bootstrap
from starlette.middleware.base import BaseHTTPMiddleware

from agent_executor import AgentExecutor
from mcp_providers.agw import set_user_token, reset_user_token

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "5000"))


def _free_port(port: int) -> None:
    """Kill any process already bound to *port* so restart never fails with EADDRINUSE."""
    import signal
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", port)) != 0:
            return  # port is free

    try:
        import subprocess

        result = subprocess.run(
            ["lsof", "-ti", f"tcp:{port}"],
            capture_output=True,
            text=True,
        )
        pids = [p.strip() for p in result.stdout.splitlines() if p.strip()]
        for pid in pids:
            try:
                os.kill(int(pid), signal.SIGTERM)
                logger.info(f"Released port {port} (killed pid {pid})")
            except (ProcessLookupError, ValueError):
                pass
    except Exception as exc:
        logger.warning(f"Could not free port {port}: {exc}")


@click.command()
@click.option("--host", default=HOST)
@click.option("--port", default=PORT)
def main(host: str, port: int):
    skill = AgentSkill(
        id="bank-statement-agent",
        name="bank-statement-agent",
        description="Parses Ukrainian bank statements from any supported format (DBF, CSV, XML, PDF, XLS, MT940), scores transaction confidence, collects human confirmation for low-confidence records, and generates a standards-compliant MT940 file for import into SAP F1564.",
        tags=["bank", "statement", "agent", "ukraine", "mt940", "finance"],
        examples=["Process this bank statement file and generate an MT940 output", "I have a CSV bank statement from PrivatBank, can you convert it to MT940?"],
        input_modes=[
            "text",
            "text/plain",
            "file",
            "data",
            "application/octet-stream",
            "text/csv",
            "application/xml",
            "text/xml",
            "application/pdf",
            "application/vnd.ms-excel",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ],
        output_modes=["text", "text/plain", "file"],
    )
    agent_card = AgentCard(
        name="bank-statement-agent",
        description="Parses Ukrainian bank statements from any supported format (DBF, CSV, XML, PDF, XLS, MT940), scores transaction confidence, collects human confirmation for low-confidence records, and generates a standards-compliant MT940 file for import into SAP F1564.",
        url=os.environ.get("AGENT_PUBLIC_URL", f"http://{host}:{port}/"),
        version="1.0.0",
        default_input_modes=[
            "text",
            "text/plain",
            "file",
            "data",
            "application/octet-stream",
            "text/csv",
            "application/xml",
            "text/xml",
            "application/pdf",
            "application/vnd.ms-excel",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ],
        default_output_modes=["text", "text/plain", "file"],
        capabilities=AgentCapabilities(streaming=True, push_notifications=False),
        skills=[skill],
    )
    server = A2AStarletteApplication(
        agent_card=agent_card,
        http_handler=DefaultRequestHandler(
            agent_executor=AgentExecutor(),
            task_store=InMemoryTaskStore(),
        ),
    )
    app = server.build()

    class JWTContextMiddleware(BaseHTTPMiddleware):
        """Extracts JWT token from Authorization header and sets it in context."""

        async def dispatch(self, request, call_next):
            auth_header = request.headers.get("authorization", "")
            token = auth_header[7:] if auth_header.lower().startswith("bearer ") else None
            token_ctx = set_user_token(token)
            try:
                return await call_next(request)
            finally:
                reset_user_token(token_ctx)

    app.add_middleware(JWTContextMiddleware)

    bootstrap(app)

    _free_port(port)
    logger.info(f"Starting A2A server at http://{host}:{port}")
    uvicorn.run(app, host=host, port=port, timeout_graceful_shutdown=5)


if __name__ == "__main__":
    main()  # pylint: disable=no-value-for-parameter  # type: ignore[call-arg]
