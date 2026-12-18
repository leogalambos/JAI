# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Bind the provider-neutral B0 callbacks to the pinned MCP Streamable HTTP SDK."""

from contextlib import asynccontextmanager
from contextvars import ContextVar
from importlib.metadata import version
import json
from urllib.parse import urlsplit

from authentication.config import Deployment, OAUTH, PRIVATE_TUNNEL, _invalid_constant, _pairs
from authentication.ingress import Rejected
from authentication.oauth import Authenticator
from authentication.tunnel import TunnelAuthenticator

from .ingress import ToolIngress
from .registry import MAX_RESPONSE_BYTES, governed_tool_contracts, tool_matrix
from .service import ToolService

_SDK_VERSION = "2.3.0"
_PROTOCOLS = frozenset({"2025-03-26", "2025-06-18", "2025-11-25", "2026-07-28"})
_HTTP_STATUS = {
    "FORBIDDEN": 403, "UNAUTHENTICATED": 401, "UNSUPPORTED_CAPABILITY": 400,
    "INVALID_INPUT": 400, "REQUEST_TOO_LARGE": 413, "RATE_LIMITED": 429,
    "REQUEST_TIMEOUT": 504, "INTEGRITY_FAILURE": 500,
}


def create_app(deployment: Deployment, authenticator: Authenticator | TunnelAuthenticator, service: ToolService, *,
               resource_scopes: frozenset[str] | None = None):
    """Build a stateless ASGI application using MCP SDK 2.3.0.

    Args:
        deployment: Validated authentication limits and exact resource URL.
        authenticator: Current bearer or verified local hop resolver, shared by the tool service.
        service: Provider-neutral callbacks backed by the local daemon and live policy.
        resource_scopes: Exact advertised OAuth scopes for an explicit discovery binding.
    Returns:
        ASGI application requiring lifespan state. Use a TLS listener with trusted
        direct peer metadata, proxy rewriting disabled and request logging disabled.
    Raises:
        ImportError: The approved SDK or one of its dependencies is absent.
        ValueError: The installed SDK version differs from the binding pin.
    """
    from anyio import Event, create_task_group, current_effective_deadline, current_time, fail_after, sleep_forever, to_thread
    from anyio.lowlevel import checkpoint
    from mcp.server.lowlevel import Server
    from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
    from mcp.server.transport_security import TransportSecuritySettings
    from mcp.shared.exceptions import MCPError
    from mcp_types import CallToolResult, ErrorData, ListToolsResult, Tool
    from starlette.responses import JSONResponse, Response
    from starlette.routing import Router

    if version("mcp") != _SDK_VERSION:
        raise ValueError(f"MCP SDK {_SDK_VERSION} is required")
    endpoint = urlsplit(deployment.resource)
    oauth = deployment.auth_mode == OAUTH
    metadata_url = deployment.protected_resource_metadata_url if oauth else None
    metadata_path = urlsplit(metadata_url).path if metadata_url is not None else None
    metadata = None if resource_scopes is None else deployment.protected_resource_metadata(scopes=resource_scopes)
    if metadata is not None and endpoint.path.startswith("/.well-known/"):
        raise ValueError("MCP resource path uses the OAuth discovery namespace")
    ingress = ToolIngress(deployment, authenticator, oauth_discovery=metadata is not None)
    credential_slot = ContextVar("jai_mcp_credential", default=None)
    schemas = {name: row["tool"]["inputSchema"] for name, row in tool_matrix()["operations"].items()
               if "tool" in row}
    if service.governed_configured:
        if deployment.auth_mode != PRIVATE_TUNNEL:
            raise ValueError("governed execution requires the admitted private connection")
        schemas.update({name: tool["inputSchema"] for name, tool in governed_tool_contracts().items()})

    async def list_tools(_context, params):
        if params is not None and params.cursor is not None:
            raise MCPError(ErrorData(code=-32602, message="INVALID_INPUT"))
        envelope = await to_thread.run_sync(service.list_tools, credential_slot.get())
        if envelope["status"] != "ok":
            raise MCPError(ErrorData(code=-32000, message=envelope["error"]["code"],
                                     data={"correlation_id": envelope["correlation_id"]}))
        return ListToolsResult(tools=[Tool.model_validate(tool) for tool in envelope["data"]["tools"]])

    async def call_tool(_context, params):
        envelope = await to_thread.run_sync(service.call_tool, credential_slot.get(), params.name, params.arguments)
        return CallToolResult(content=[], structuredContent=envelope, isError=envelope["status"] != "ok")

    sdk = Server("JAI" if metadata is not None or not oauth else "JAI B0", version="1",
                 on_list_tools=list_tools, on_call_tool=call_tool,
                 get_tool_input_schema=schemas.get)
    manager = StreamableHTTPSessionManager(
        sdk, stateless=True, json_response=True, max_request_body_size=deployment.max_request_bytes,
        security_settings=TransportSecuritySettings(
            allowed_hosts=[endpoint.netloc], allowed_origins=[f"https://{endpoint.netloc}"],
        ),
    )

    @asynccontextmanager
    async def lifespan(_app):
        async with manager.run(), create_task_group() as operations:
            yield {"jai_mcp_operations": operations}

    lifecycle = Router(lifespan=lifespan)

    async def complete(scope, body, credential, admission, response, ready):
        token = credential_slot.set(credential)
        try:
            await manager.handle_request(scope, _replay(body, sleep_forever), response.capture)
        except Exception:
            response.rejection = Rejected("INTEGRITY_FAILURE")
        finally:
            credential_slot.reset(token)
            admission.__exit__(None, None, None)
            ready.set()

    async def dispatch(scope, receive):
        raw_path = scope.get("raw_path")
        if raw_path is None or scope.get("query_string") or scope.get("root_path"):
            raise Rejected("FORBIDDEN")
        target = raw_path.decode("latin-1")
        method = scope.get("method")
        discovery = metadata is not None and target == metadata_path
        if (scope.get("scheme") != "https" or (metadata is None and method != "POST")
                or (not discovery and target != endpoint.path)):
            raise Rejected("FORBIDDEN")
        headers = [(key.decode("latin-1"), val.decode("latin-1")) for key, val in scope["headers"]]
        declared = dict(headers).get("content-length", "0")
        if not declared.isascii() or not declared.isdecimal() or len(declared) > 10:
            raise Rejected("INVALID_INPUT")
        if int(declared) > deployment.max_request_bytes:
            raise Rejected("REQUEST_TOO_LARGE")
        admission = ingress.admit(
            scheme=scope["scheme"], peer=(scope.get("client") or ("", 0))[0],
            method=method, target=target, headers=headers, body_bytes=int(declared), discovery=discovery,
            transport_proof=scope.get("state", {}).get("jai_mcp_transport_proof") if not oauth else None,
        )
        credential = await to_thread.run_sync(admission.__enter__)
        try:
            if discovery or method != "POST":
                admission.__exit__(None, None, None)
                return (JSONResponse(metadata, headers={"Cache-Control": "no-store"}) if discovery
                        else Response(status_code=405, headers={"Allow": "POST"}))
            body = await _read_body(receive, deployment.max_request_bytes)
            _check_protocol(headers, body)
            response = _SDKResponse()
            ready = Event()
            operations = scope["state"]["jai_mcp_operations"]
            await checkpoint()
            if current_time() >= current_effective_deadline():
                raise Rejected("REQUEST_TIMEOUT")
            operations.start_soon(complete, scope, body, credential, admission, response, ready)
        except BaseException:
            admission.__exit__(None, None, None)
            raise
        # A timed-out or disconnected caller can retry while the original operation drains.
        await ready.wait()
        return response

    async def app(scope, receive, send):
        if scope["type"] == "lifespan":
            await lifecycle(scope, receive, send)
            return
        if scope["type"] != "http":
            raise RuntimeError("Only HTTP and ASGI lifespan are supported")
        try:
            with fail_after(deployment.request_timeout_seconds):
                response = await dispatch(scope, receive)
            if isinstance(response, _SDKResponse):
                await response.send(send)
            else:
                await response(scope, receive, send)
        except (Rejected, TimeoutError) as failure:
            rejected = failure if isinstance(failure, Rejected) else Rejected("REQUEST_TIMEOUT")
            challenge = {}
            if rejected.code == "UNAUTHENTICATED":
                value = "Bearer"
                if metadata is not None:
                    value += f' resource_metadata="{metadata_url}", scope="{" ".join(metadata["scopes_supported"])}"'
                    challenge["Cache-Control"] = "no-store"
                challenge["WWW-Authenticate"] = value
            await JSONResponse({"error": rejected.code, "correlation_id": rejected.correlation_id},
                               _HTTP_STATUS[rejected.code], headers=challenge)(scope, receive, send)

    return app


async def _read_body(receive, limit):
    body = bytearray()
    while True:
        event = await receive()
        if event["type"] != "http.request":
            raise Rejected("INVALID_INPUT")
        chunk = event.get("body", b"")
        if len(chunk) > limit - len(body):
            raise Rejected("REQUEST_TOO_LARGE")
        body.extend(chunk)
        if not event.get("more_body", False):
            return bytes(body)


def _check_protocol(headers, body):
    protocol = dict(headers).get("mcp-protocol-version")
    if protocol is not None and protocol not in _PROTOCOLS:
        raise Rejected("UNSUPPORTED_CAPABILITY")
    try:
        # Apply the same strict JSON rules as authentication before the SDK interprets the message.
        message = json.loads(body.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        raise Rejected("INVALID_INPUT") from None
    if not isinstance(message, dict):
        raise Rejected("INVALID_INPUT")
    if message.get("method") == "initialize":
        params = message.get("params")
        offer = params.get("protocolVersion") if isinstance(params, dict) else None
        if not isinstance(offer, str) or offer not in _PROTOCOLS or offer == "2026-07-28":
            raise Rejected("UNSUPPORTED_CAPABILITY")


def _replay(body, receive):
    async def replay():
        nonlocal body
        if body is None:
            return await receive()
        first, body = body, None
        return {"type": "http.request", "body": first, "more_body": False}
    return replay


class _SDKResponse:
    def __init__(self):
        self.events = []
        self.bytes = 0
        self.rejection = None

    async def capture(self, event):
        self.bytes += len(event.get("body", b""))
        if self.bytes > 2 * MAX_RESPONSE_BYTES or len(self.events) >= 3:
            self.rejection = Rejected("INTEGRITY_FAILURE")
        if self.rejection is None:
            self.events.append(event)

    async def send(self, send):
        if self.rejection is not None:
            raise self.rejection
        if not self.events:
            raise Rejected("INTEGRITY_FAILURE")
        start, *parts = self.events
        body = b"".join(event["body"] for event in parts if "body" in event)
        if body:
            try:
                payload = json.loads(body)
            except ValueError:
                raise Rejected("INTEGRITY_FAILURE") from None
            if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
                # SDK validation messages may contain raw input and internal diagnostics.
                error = payload["error"]
                safe = {"code": error["code"], "message": "MCP request rejected"}
                if error.get("message") in _HTTP_STATUS:
                    safe["message"] = error["message"]
                    if "data" in error:
                        safe["data"] = error["data"]
                payload["error"] = safe
                body = json.dumps(payload, separators=(",", ":")).encode()
                start["headers"] = [(k, v) for k, v in start["headers"] if k != b"content-length"]
                start["headers"].append((b"content-length", str(len(body)).encode()))
        await send(start)
        await send({"type": "http.response.body", "body": body})
