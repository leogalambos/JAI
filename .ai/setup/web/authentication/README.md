# OAuth and single-user deployment foundation

The Python package provides an in-process OAuth resource-server boundary.
It has no HTTP listener. Add `.ai/setup/web` to the import path and
use the installed project JSON Schema dependency. The verifier uses
Python's HTTPS client, TLS context and system certificate validation or
an owner-provisioned CA file. The test environment additionally needs the
OpenSSL CLI to generate disposable TLS fixture certificates.

## Configure and check locally

1. Copy [deployment.example.json](deployment.example.json) to a private
   operator-owned location. Set the exact HTTPS resource URL that the
   client registers and uses as its OAuth resource indicator. The resource
   URL is also the only accepted audience. Its host and path are case
   and byte sensitive at this boundary. Omit the default HTTPS port 443
   from URLs. Specify the exact issuer and the
   HTTPS introspection URL on the issuer's origin, established through
   the owner's administration channel. Provision an introspection client
   with permission to introspect access tokens for this resource.
2. Keep the listener bound to `127.0.0.1` or `::1`. The default exposure
   is loopback. For independent operator-managed remote deployment,
   explicitly select `https-proxy` or `private-tunnel` and configure the
   HTTPS public resource identifier. Keep the backend private and use
   endpoint TLS or an authenticated TLS edge terminating in a trusted
   local loopback hop. Restrict backend access to the intended listener
   and edge using OS isolation and minimal permissions. A locally
   connected peer gains no authorization from its address.
3. Run the static doctor from the checkout. Expect `OK (configuration
   only)` with exit 0. Exit 2 and `INVALID_CONFIG` indicate failure.
   The doctor reads one bounded config file. It performs no network,
   enrollment, credential, service or filesystem-write operations.

   ```sh
   PYTHONPATH=.ai/setup/web python3 -m authentication.config .ai/setup/web/authentication/deployment.example.json
   ```

4. At runtime, call `Authenticator.preflight()` before enabling ingress.
   The supervisor supplies one current, exact client/subject enrollment
   and the introspection runtime secret. A false result disables ingress.
   Fix the enrollment or inject its current credential, then repeat
   preflight. Preflight checks local prerequisites. Exercise TLS and
   actual authentication separately in a qualified transport.
5. For a future Work connection, choose the documented private MCP tunnel
   where available or an operator-authorized HTTPS endpoint. Verify the
   actual workspace, OAuth client and tunnel support before enabling a
   binding. The tunnel setup, registration, protocol negotiation and
   remote reachability are separate qualification work. Other hosts
   can reuse this resource server with their own qualified transport
   and authorization server configuration.
6. On certificate, issuer, enrollment or authorization failures, stop
   admitting requests. Withdraw any connection through its operator
   controls and remove the private edge route before correcting settings.
   Rotate the verifier credential at the IdP, then update the injected
   value. The backend has no credential cache to purge. Preserve the
   private state directory and existing native trust stores.

A later container deployment should use a non-root identity, read-only
application image, private writable state volume and restrictive egress.
Allow DNS through the approved resolver and HTTPS only to the configured
authorization server and any operator-approved tunnel endpoints. Inject
secrets through the trusted supervisor. Keep host signing keys, host
home directories and container-management sockets outside the container.

## OAuth contract

The selected verifier is [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662)
introspection for opaque bearer access tokens. It sends a form POST with
`token` and `token_type_hint=access_token`, authenticated with OAuth
`client_secret_basic`. The exact introspection endpoint is configured
directly. The verifier makes no discovery or JWKS requests, takes no
endpoint from tokens or model input, uses no HTTP environment proxies,
and follows no redirects. Certificate verification includes the configured
HTTPS hostname. Set egress restrictions and ownership of DNS/CA trust at
the operator boundary. Select an authorization server that returns
`active=false` for inactive, revoked or non-access tokens under this
introspection registration.

Accepted tokens have a bounded opaque wire form using ASCII letters,
digits, underscore, tilde, plus, slash, hyphen and optional trailing
padding. JWT wire formats and sender-constrained tokens are outside this
contract. The response is a bounded UTF-8 JSON object with unique members.
It must report `active: true`, `token_type: Bearer`, exact `iss`, `sub`
and `client_id`, integral UTC `exp`, and an explicit space-separated
`scope` drawn from the existing assurance scope vocabulary for MCP. The
audience must be the exact resource string or a singleton array holding
it. If present, `resource` must match too. Optional integral `nbf` and
`iat` are checked against the trusted clock. Clock leeway defaults to zero
and is capped at 30 seconds. Local enrollment constrains client and
subject, owns the tenant mapping and intersects operation grants with the
token scopes. No token claim grants authority, worker or reviewer status.

The resource server makes a fresh check for every authentication,
including before an existing local daemon idempotent response can be returned.
The authorization server owns access-token validity, key changes and
token revocation. Local enrollment and introspection credential validity
are checked again after the network round trip. A failed, stale, oversized,
redirected or timed-out check denies access. Local timeouts and bounded
workers also cover a nonresponsive IdP. If the OS resolver stalls, its
worker continues to hold a slot until it exits. Correct the IdP/resolver
first and restart the private listener if it cannot recover its slots.

`Deployment.protected_resource_metadata()` supplies the exact RFC 9728
resource identifier, issuer, supported scopes and header-based bearer
method. The transport should expose the metadata for the exact resource
and link to it from the `WWW-Authenticate` Bearer challenge using
`resource_metadata`. For an example resource of
`https://relay.example.invalid/jai/mcp`, publish metadata at
`https://relay.example.invalid/.well-known/oauth-protected-resource/jai/mcp`.
Check that client-side authorization server discovery resolves to the same
configured issuer. The OAuth client and IdP own authorization-code PKCE
(S256), redirect URI registration, authenticated user interaction and
consent. The client obtains a token for the exact resource using the
OAuth resource indicator and requests the minimum necessary scopes.
Test metadata, client registration, token issuance and consent in the
actual transport before offering an attachment.

## Python interfaces

| Interface | Integration boundary |
| --- | --- |
| `config.Deployment.from_json(raw)` | Load a bounded document governed by the [v1 config schema](config.schema.json). Invalid content raises `ValueError("INVALID_CONFIG")`. |
| `secrets.SecretStore.get(purpose)` | Provide a `Secret(value, expires_at)` from an owner-controlled source. `InjectedSecrets(lookup)` is the available adapter for runtime injection. Use `Purpose.OAUTH_INTROSPECTION` for the verifier. `Purpose.PROVIDER_API` is separate and unused by B-read/B0. Operator receipts/proofs and native account sessions stay in their existing domains. |
| `oauth.Authenticator(deployment, secrets, enrollment, clock=..., cafile=...)` | `enrollment()` returns the one current `Enrollment(subject, client_id, tenant, operations)` or `None`. Call `authenticate(header)` with a transport-owned header slot. It returns a frozen `Principal(tenant, subject, issuer, client_id, scopes, operations, kind)` or `None`. |
| `policy.Authorization(authenticator, resolve).authorize(header, ...)` | For independent handlers, resolve the exact object within the authenticated caller's visible namespace and return None for invisible objects. Use `ObjectPolicy(tenant, owner, engagement, object_id, revision, context)` from trusted state. assurance evaluates the operation, effect, profile ceiling, current evidence and existing policy/guard facts. The decision carries an opaque correlation ID and only includes the principal on success. |
| `ingress.Ingress(deployment).admit(...)` | Hold the context manager for the request lifetime. Check original unmerged headers, exact Host, path and Origin, the actual loopback socket peer, and global concurrency/rate and byte limits. The context manager yields the bearer header for MCP. |
| `ingress.check_browser_proof(session, nonce, basis=..., consume=...)` | After browser ingress and separate browser session authentication, delegate expiry, exact request binding and atomic one-use consumption to trusted browser session state. Invalid or replayed proof raises `Rejected`. |

For consumers of the local daemon, adapt the verified principal's
`tenant`, `subject`, `kind`, `scopes` and `operations` to its
documented `Principal` in the daemon's `authenticate(session)` callback.
The daemon authenticates on entry and again under its state lock, so
size the IdP latency budget for two introspection trips per daemon call.
Keep the credential handle separate from the decoded request. Use the
daemon's own object resolver and assurance transaction authorization there.
Standalone handlers use `Authorization` and must resolve trusted policy
and authorize again in their consuming transaction before any effect or
cached result. Treat denial as final for that call. A bearer with
`receipt:submit` and an explicit `jai_submit_receipt` grant can relay public
receipts for an enrolled native engagement. The authentication principal remains an
operator. A native signature from the enrolled purpose-specific key is the
authority credential, and assurance evaluates the corresponding effect.
[Public receipt relay](../authority/README.md)

Authorization results include `AUTHORIZED`, `UNAUTHENTICATED`,
`FORBIDDEN`, `NOT_FOUND`, `INVALID_INPUT`, `STALE_REVISION` and
`UNSUPPORTED_CAPABILITY`. An absent or unauthorized target and a failed
target lookup use the same `NOT_FOUND` response. Auth failures collapse
to one credential refusal. Ingress raises `Rejected` with
`INVALID_INPUT`, `FORBIDDEN` or `RATE_LIMITED` and an opaque correlation
ID. Map codes to the transport's stable errors without echoing input or
forwarding IdP responses or exception text.

## Transport and browser requirements

The adapter must bound actual bytes and parsing before decoding JSON,
reject duplicate members and ambiguous framing such as simultaneous
Transfer-Encoding and Content-Length, and apply header/body,
connection, idle and request deadlines. This foundation checks the size
provided by the trusted transport and sets its introspection deadline.
The transport owns the configured end-to-end request timeout, connection
limits and rejection of malformed traffic before admission. Preserve
real socket peer information. Strip forwarding headers at the edge,
preserve the external Host verbatim, and never reconstruct authorization
from forwarding or host UI metadata. Disable permissive CORS. Enforce
regular checks for every HTTP message sharing a stream and terminate
streams when their authorization expires or is revoked.

Browser handoff is opt-in at a dedicated HTTPS origin on a separate host.
Use same-origin POSTs, Secure HttpOnly host-only cookies with SameSite
restrictions, exact Origin and a one-use CSRF proof bound to the authenticated
session, purpose and exact native request. Handle nonce consumption and
receipt replay atomically at their respective boundaries. Keep the browser
outside model tools and iframes. Disable cross-origin credential sharing,
third-party scripts and query-string credentials. The foundation supplies
the checks and the callback contract. The browser session, nonce and
signer implementations are separate work.

Never record bearer headers, cookie values, URLs with queries, token or
introspection bodies, provider keys, scope evidence payloads or exception
traces in request logs. The foundation returns opaque correlation IDs and
short codes and has no persistent diagnostics. An adapter may record an
allowlisted code, timestamp and correlation ID in private telemetry.
Configure bounded size and retention there, for example daily rotation
with seven days of retention, and keep native governance audit retention
under existing policy.
