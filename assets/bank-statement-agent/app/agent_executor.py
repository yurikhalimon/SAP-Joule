import base64
import logging
import os
import tempfile
from opentelemetry import trace

from langchain_core.messages import SystemMessage
from langchain_core.messages.utils import count_tokens_approximately

from a2a.server.agent_execution import AgentExecutor as A2AAgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import (
    FilePart,
    InternalError,
    Part,
    TaskState,
    TextPart,
    UnsupportedOperationError,
)
from a2a.utils import new_agent_text_message, new_task
from a2a.utils.errors import ServerError

from agent import SampleAgent
from datetime_tool import get_datetime_tool
from load_skill_resources import get_load_skill_resource_tool
from mcp_providers.agw import get_mcp_tools
from prompt_injection_detector import wrap_tool
from file_ingest_tool import file_ingest_tool
from extract_transactions_tool import extract_transactions_tool
from generate_mt940_tool import generate_mt940_tool
from audit_log_tool import audit_log_tool
from google_drive_tool import list_drive_files, download_drive_file
from s4hana_import_tool import import_mt940_to_s4hana

logger = logging.getLogger(__name__)


class AgentExecutor(A2AAgentExecutor):
    def __init__(self):
        self.agent = SampleAgent()
        self.skill_tools = [
            get_datetime_tool(),
            *get_load_skill_resource_tool(),
            file_ingest_tool,
            extract_transactions_tool,
            generate_mt940_tool,
            audit_log_tool,
            list_drive_files,
            download_drive_file,
            import_mt940_to_s4hana,
        ]

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Execute the agent and stream results back via A2A protocol.

        Discovers and loads MCP tools from Agent Gateway before each execution.
        The user token is read from the context var set by JWTContextMiddleware.

        Args:
            context: Request context containing user input and task info
            event_queue: Queue for publishing task status updates

        Raises:
            ServerError: On unrecoverable agent execution errors
        """
        query = context.get_user_input()
        task = context.current_task
        if not task:
            assert context.message is not None, "Cannot create task without a message"
            task = new_task(context.message)
            await event_queue.enqueue_event(task)

        # Extract uploaded files from the A2A message parts and save to temp files.
        # For each file part found, save it to disk and append the path to the query
        # so the agent can pass it directly to the file_ingest_tool.
        uploaded_file_paths = []
        if context.message and context.message.parts:
            for part in context.message.parts:
                if isinstance(part.root, FilePart):
                    file_part = part.root
                    file_ref = file_part.file
                    # Determine filename
                    filename = getattr(file_ref, "name", None) or "uploaded_file"
                    # Get bytes: prefer bytes, fall back to base64-encoded uri data
                    file_bytes = None
                    if hasattr(file_ref, "bytes") and file_ref.bytes:
                        raw = file_ref.bytes
                        file_bytes = base64.b64decode(raw) if isinstance(raw, str) else raw
                    elif hasattr(file_ref, "uri") and file_ref.uri:
                        uri = file_ref.uri
                        if uri.startswith("data:"):
                            # data URI: data:<mime>;base64,<data>
                            try:
                                _, encoded = uri.split(",", 1)
                                file_bytes = base64.b64decode(encoded)
                            except Exception:
                                logger.warning("Could not decode data URI for file %s", filename)
                    if file_bytes:
                        suffix = os.path.splitext(filename)[1] or ""
                        with tempfile.NamedTemporaryFile(
                            delete=False, suffix=suffix, prefix="bank_stmt_"
                        ) as tmp:
                            tmp.write(file_bytes)
                            tmp_path = tmp.name
                        uploaded_file_paths.append((filename, tmp_path))
                        logger.info("Saved uploaded file '%s' to temp path: %s", filename, tmp_path)

        # Augment the query with file paths so the agent can call file_ingest_tool
        if uploaded_file_paths:
            file_info = "\n".join(
                f"- Original name: {name}, local path: {path}"
                for name, path in uploaded_file_paths
            )
            query = (
                f"{query}\n\n"
                f"The following file(s) have been uploaded and saved locally:\n{file_info}\n"
                f"Please process each file using the file_ingest_tool with the provided local path."
            )

        # Load MCP tools — user token is read from context var set by JWTContextMiddleware
        tools = []
        try:
            tools = await get_mcp_tools()
            if not tools:
                logger.warning("No tools returned from Agent Gateway")
        except Exception as e:
            logger.error(f"Failed to load tools from Agent Gateway: {e}")

        tools = [*tools, *self.skill_tools]

        # Wrap all tools with prompt injection scanning for uniform protection
        tools = [wrap_tool(t) for t in tools]

        from agent import get_system_prompt
        _system_prompt = get_system_prompt()
        _msg_tokens = count_tokens_approximately([SystemMessage(content=_system_prompt)])
        _total_tokens = count_tokens_approximately([SystemMessage(content=_system_prompt)], tools=list(tools))
        logger.info(
            "Loaded %d tool(s); token estimate — prompt: %d, tools: %d, total: %d",
            len(tools), _msg_tokens, _total_tokens - _msg_tokens, _total_tokens,
        )

        updater = TaskUpdater(event_queue, task.id, task.context_id)

        try:
            async for item in self.agent.stream(query, task.context_id, tools=tools):
                is_task_complete = item["is_task_complete"]
                require_user_input = item["require_user_input"]
                content = item["content"]

                if require_user_input:
                    # Agent requests more input
                    await updater.update_status(
                        TaskState.input_required,
                        new_agent_text_message(content, task.context_id, task.id),
                        final=True,
                    )
                    break
                elif is_task_complete:
                    # Completed: add artifact and complete task
                    await updater.add_artifact(
                        [Part(root=TextPart(text=content))], name="agent_result"
                    )
                    await updater.complete()
                    break
                else:
                    # Working status update
                    await updater.update_status(
                        TaskState.working,
                        new_agent_text_message(content, task.context_id, task.id),
                    )
        except Exception as e:
            logger.exception("Agent execution error")
            raise ServerError(error=InternalError()) from e

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise ServerError(error=UnsupportedOperationError())
