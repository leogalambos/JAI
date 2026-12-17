# Operate a JAI B-read feasibility listener

Use a dedicated non-root service account on Linux and a disposable synthetic
fixture. The launcher composes the existing JAI daemon, an authentication mode,
assurance evaluator, portable catalogue and stateless Streamable HTTP adapter.
The fixture permits time-limited authenticated reads and reports capability
qualification as `unqualified`. It contains no native Fabric enrollment,
receipt relay or model carrier. Production attachment and release have
separate qualification.

## Prepare the fixture runtime

Use the operator-admitted CPython and hash-pinned SDK/ASGI closure from the
local transport qualification. Check the trusted runtime manifest and its
files before each new deployment. Keep the executable source, Python
dependencies, catalogue and authority configuration under operator control.
Use a private working directory and `umask 077`. Exclude native home and
trust directories, signing material and production data from this process.
The fixture uses MCP SDK 2.3.0 and the admitted Uvicorn 0.57.0 with h11.
Inspector and its Node tooling belong to the separate local test environment.

Build the [canonical inventory](../README.md) and [portable catalogue](../routing/README.md)
from the same reviewed checkout and matching assurance matrices. Use a
dedicated synthetic `LocalState` database, with one fixture engagement owned
by the enrolled subject and an unrelated owner or tenant record for the
negative case. Create and review its snapshot locally, using existing daemon
fixture operations. Restore approved snapshot bytes to a new private location
with `LocalState.restore` if needed. Keep this database under the exclusive
control of the fixture process during service. A worker or other daemon
sharing the database would invalidate the state pin after startup.

## Configure OAuth

`oauth` is the default authentication mode. Prepare a private configuration
file and fill the values below. Use the actual
bundle source and policy pins, catalogue manifest SHA-256, canonical
`LocalState.snapshot()` SHA-256 and independently verified runtime-manifest
SHA-256. The runtime pin labels the verified operating inputs in assurance
scope. The doctor checks its form and the operator verifies its contents.
`probe_until` and `secret_until` are integer UTC epoch seconds. Set a short
window of at most 24 hours from startup, with the credential current through
that window. The numbers below are placeholders.

```json
{
  "schema_version": "jai-web-read-probe/1",
  "profile": "B-read",
  "deployment": {
    "schema_version": "jai-web-deployment/1",
    "auth_mode": "oauth",
    "issuer": "https://idp.example.invalid",
    "introspection_endpoint": "https://idp.example.invalid/oauth/introspect",
    "resource": "https://localhost:18791/jai/mcp",
    "introspection_client_id": "jai-introspector",
    "bind": "127.0.0.1",
    "port": 18791,
    "exposure": "loopback"
  },
  "enrollment": {
    "subject": "issuer-assigned-subject",
    "client_id": "work-oauth-client",
    "tenant": "fixture"
  },
  "pins": {
    "source": "replace-with-source-sha256",
    "policy": "replace-with-policy-sha256",
    "catalogue": "replace-with-catalogue-manifest-sha256",
    "state": "replace-with-snapshot-sha256",
    "runtime": "replace-with-runtime-manifest-sha256"
  },
  "probe_until": 0,
  "secret_until": 0,
  "ir_directory": "/srv/jai-probe/ir",
  "catalogue_directory": "/srv/jai-probe/catalogue",
  "state_directory": "/srv/jai-probe/state",
  "tls_certificate": "/srv/jai-probe/tls/server.pem",
  "tls_key": "/srv/jai-probe/tls/server-key.pem",
  "idp_ca": null
}
```

The account running the launcher must own the config, introspection
credential and TLS listener key. Use mode `0600` or `0400` on these files
and restrict access to their parent directories. The supervisor injects
the introspection secret as a single printable ASCII value in a private
file, with an optional final LF. Use a dedicated TLS listener key and
certificate chain issued for the name the client or edge verifies.
`idp_ca: null` uses system trust. Set an absolute CA file for an approved
private IdP. Use distinct introspection and Work OAuth registrations.
Rotate the introspection credential by stopping the service, changing the
injected file and expiry, then running the doctor before restart.

### Doctor, start and stop with OAuth

Set the shell variables to absolute paths under operator control.
Run the doctor and serve commands with the same Python executable and
configuration. The doctor checks pins, startup policy and local credential
format and expiry. It opens the prepared SQLite state and validates TLS
configuration. It makes no IdP connection. Success prints
`B_READ_DOCTOR_OK (local startup checks)`. Exit 2 and
`B_READ_STARTUP_REFUSED` indicate failure. Check the local inputs privately.

```sh
umask 077
export PYTHONPATH="$JAI_ROOT/.ai/setup/web:$JAI_ROOT/.ai/runtime/tools"
"$JAI_PYTHON" -B -P -m mcp_b0.read_probe doctor --config "$JAI_CONFIG" \
  --introspection-secret-file "$JAI_OAUTH_SECRET_FILE"
"$JAI_PYTHON" -B -P -m mcp_b0.read_probe serve --config "$JAI_CONFIG" \
  --introspection-secret-file "$JAI_OAUTH_SECRET_FILE"
```

Run `serve` under a foreground supervisor with a bounded lifetime and
no automatic restart for this probe. From loopback, use the expected Host
and verify the certificate. Confirm an anonymous `POST /jai/mcp` returns
401 and the Bearer discovery challenge. Fetch the exact HTTPS
`/.well-known/oauth-protected-resource/jai/mcp` resource named there.
Expect the configured resource and issuer, the `header` bearer method
and the scopes `artifact:read catalog:read engagement:read`. For an
authenticated stateless client, use `POST` on the MCP resource.
Authenticated GET and DELETE return 405 for this binding. The listener
does not issue OAuth tokens.

Stop the foreground process with Ctrl-C or have its supervisor send
SIGTERM, then confirm the loopback port is closed. The probe window
ends authenticated access even if shutdown is delayed. For remote
rollback, close the public route first, disconnect the Work app using
the owner controls, revoke the probe grant and stop the process.
Retain only authorized, redacted evidence and recheck the synthetic
state pin. A fresh window requires reviewed configuration and current
credentials.

### Attach with OAuth under explicit owner authorization

The owner approves the exact external URL or supported private tunnel,
TLS edge, Work workspace, OAuth client and issuer, one synthetic subject
and the bounded test window before external changes. Keep the daemon
on loopback TLS. With the approved route, set `deployment.exposure`
to `https-proxy` or `private-tunnel`, set the actual HTTPS resource
and pass `--approved-edge` to doctor and serve. The flag selects an
already approved edge configuration. It does not create one.

Expose only the configured MCP path and its path-specific OAuth
metadata GET. Preserve the exact public Host and raw path, strip
`Forwarded`, `X-Forwarded-*`, `X-Real-IP` and `Via`, and do not rewrite
the backend peer or TLS scheme. Verify TLS on both hops. Restrict
backend access to the private edge and service account. Enforce
header-read and idle deadlines, connection and request/body ceilings,
and reject ambiguous framing at the edge. The app applies the
configured request deadline only once the transport parses the HTTP
headers. Apply egress limits for the approved IdP and resolver. Disable
access and body logging across the listener, edge and IdP, and keep
bearers, OAuth codes, credentials and response bodies out of traces.

Configure the authorized Work client at the IdP for authorization code
with PKCE S256, the exact redirect URI shown by the actual host, and
consent for the three advertised read scopes. Confirm that client-side
authorization server discovery identifies the exact configured issuer
and that token issuance uses the exact resource indicator and audience.
The IdP must issue a supported opaque bearer token, support HTTPS
introspection, return the required issuer, client, subject, audience,
expiry and scope claims, and reflect revocation. Select registration
supported by both the IdP and the actual Work surface. When the client
identity is assigned during registration, keep the service disconnected
until that exact ID is enrolled and the doctor passes again.

In the approved Work workspace, open its custom MCP app or connection
management surface. Enter the authorized MCP URL or eligible tunnel
binding, choose OAuth, and link only the approved synthetic IdP
subject. Check the consent and selected tools before using the app.
If the authenticated control or read tool support is absent, record
the observed plan and surface as blocked and roll back. Keep the approved
read scopes. Only the OAuth metadata GET is public. MCP tool discovery
and calls require OAuth. Confirm an
actual Work tool invocation and compare its structured result with the
pinned fixture. Use a separate approved diagnostic client for direct
hidden-tool and OAuth failure cases.

## Configure the private single-user tunnel

Select `private-tunnel-single-user` only for an owner-approved private tunnel
that restricts both app use and every associated platform context to one
authorized operator. Use an outbound connection and dedicate the tunnel,
tunnel client process and local client key to this deployment. Keep the
backend loopback-only. The launcher requires a verified TLS client
certificate and pins the exact adapter leaf. The adapter must independently
verify the server certificate and the name or IP in the local URL.

Use the common fixture settings above with the following replacement values
for `deployment`, `enrollment` and `tunnel`. Omit `secret_until` and
`idp_ca`. Keep `profile` at `B-read` and set `probe_until` to an integer UTC
deadline at most 24 hours after startup. Use the existing source, policy,
catalogue and state pins, and verify an updated runtime manifest.

```json
{
  "deployment": {
    "schema_version": "jai-web-deployment/1",
    "auth_mode": "private-tunnel-single-user",
    "exposure": "private-tunnel",
    "resource": "https://127.0.0.1:18791/jai/mcp",
    "bind": "127.0.0.1",
    "port": 18791
  },
  "enrollment": {
    "subject": "synthetic-owner",
    "tenant": "fixture"
  },
  "tunnel": {
    "connection_id": "replace-with-the-exact-tunnel-id",
    "access_boundary_sha256": "replace-with-the-reviewed-access-boundary-digest",
    "client_certificate": "/srv/jai-probe/tls/adapter.pem",
    "client_certificate_sha256": "replace-with-the-SHA-256-of-the-adapter-leaf-DER"
  }
}
```

Set `enrollment` to the prepared fixture owner and tenant. Each call uses
that server-owned principal and the fixed scopes
`artifact:read catalog:read engagement:read`. The principal describes the
deployment. A call conveys no personal identity assertion or local
operator attestation. The local URL must identify the exact loopback
address and port, or use `localhost` with that port. Keep the adapter's
target host and path consistent with the URL. The listener accepts
stateless Streamable HTTP POSTs at the configured MCP path. OAuth
metadata, browser handoff, bearer headers, forwarded headers and identity
headers have no role in this binding.

For a tunnel client that relays `X-Forwarded-*` metadata, set
`tunnel.discard_x_forwarded` to `true` for that deployment. After the
pinned client certificate has been verified, the listener discards those
fields before passing the request to MCP. Original header size and count
limits still apply, and duplicate or malformed forwarding fields are
rejected. The listener continues to use the socket peer and TLS state,
and still enforces the direct Host, Origin and request path. The default
is `false`. Enabling it changes the deployment binding reported by doctor
and requires matching deployment evidence.

Use a dedicated non-CA TLS client leaf with only the `clientAuth` extended
key usage and validity through the probe deadline. A self-signed leaf
works as the exact trust anchor. Give the daemon a single PEM certificate
file it owns with mode `0600` or `0400`. Keep the corresponding private
key in the dedicated tunnel client's protected credential store. The
daemon has its own server key and the tunnel control plane has its own
restricted credential. Provision the server certificate with a SAN that
matches the local HTTPS target. Keep certificate verification enabled and
confine the adapter to this one channel, with no public proxy, auxiliary
channel or shared listener. Apply bounded connection, header-read and
idle deadlines around the trusted adapter and give it access only to the
configured backend and approved provider endpoints.

Run the same doctor and serve commands with `--config "$JAI_CONFIG"`.
Omit `--introspection-secret-file` and `--approved-edge`. The doctor
prints the versioned deployment binding after its startup result. Retain
that binding with the exact source, policy, fixture and runtime pins.
The `access_boundary_sha256` is the digest of the privately reviewed
record of the actual workspace, Platform access grants and association
settings, tunnel and local process configuration. Doctor verifies local
configuration and certificate pins. Exclusive upstream use requires
owner inspection and attributable live evidence.

Run the daemon and tunnel client under a bounded supervisor. Tie the
listener lifetime to the dedicated adapter, with automatic stop on loss
of its trusted connection or revocation and no automatic restart during
qualification. On disablement or at the end of the window, disconnect or
disable the app or tunnel, stop the adapter and daemon, confirm no port
or alternate route is available, revoke the control-plane key and retire
the adapter credential. Verify the fixture snapshot after teardown.
Check the three read scopes, seven tools and direct negatives locally
before any attachment. If one-person access across the actual host and
Platform contexts cannot be established, leave this mode disabled.
