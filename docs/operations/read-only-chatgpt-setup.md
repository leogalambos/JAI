# Run the private JAI read-only service

Start with [Set up JAI with read-only access](../getting-started/chatgpt-mcp-read-only.md)
to install the dependencies and obtain the plugin ZIP. The operator commands
below are included in the universal JAI archive. For the other connected
products see [Connect JAI to ChatGPT](../getting-started/chatgpt-mcp.md). Run them from its extracted
directory, using the Python environment prepared in that guide.

For new distributions, the outer read-only download
`jai-read-only-<version>-chatgpt.zip` contains the inner plugin
`jai-read-only-mcp-<version>-chatgpt.zip` and its verification files. Releases
through 26.12.5 retain the original outer `jai-chatgpt-read-only-<version>.zip`
and inner `jai-chatgpt-mcp-<version>.zip`. Extract the outer download and verify
the retained inner package before preparing the service.

JAI runs on your Linux workstation. OpenAI's tunnel client makes an outbound
connection so ChatGPT can reach JAI without a public listener. JAI and the
tunnel client authenticate each other locally with certificates. You control
which account can use the tunnel, which records JAI can read and when the
connection stops.

Use a dedicated non-root operator on Linux with `/proc` mounted, local
storage, SQLite 3.37 or later with Python serialization support, Bash, GNU
timeout, OpenSSL 3, curl and an accurate clock. Obtain tunnel client 0.0.23
through OpenAI and verify the binary digest through your trusted source.
[OpenAI tunnel setup](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
· [Tunnel client releases](https://github.com/openai/tunnel-client/releases).

## Offline dependency installation

If your organisation installs packages offline, use its approved package
directory and requirements file instead of the online pip command. The
requirements file must include hashes for the complete dependency set.

```sh
"$JAI_PYTHON" -m pip install --no-index --find-links "$WHEELS" --require-hashes -r "$WHEEL_LOCK"
```

Set `WHEELS` to the approved package directory and `WHEEL_LOCK` to its
requirements file. Pass `--wheel-lock "$WHEEL_LOCK"` to `prepare` to record
that file in the local runtime manifest.

## 1. Review who can connect

Create or select a dedicated tunnel in [OpenAI Platform](https://platform.openai.com/settings/organization/tunnels).
Associate it with the intended ChatGPT Work workspace. Confirm that only
your authorised operator can use the tunnel and plugin across all associated
organisations and workspaces. Ask your administrator to check the separate
[workspace and Platform permissions](../getting-started/chatgpt-mcp-read-only.md#check-platform-eligibility-separately)
if you cannot confirm that boundary.

Put the restricted tunnel credential in an owner-only file using your
credential manager. This credential lets the client poll OpenAI. Pass its
file path to JAI and keep the credential itself out of commands and logs.
Record the workspace, organisation, tunnel, operator, effective permissions,
verified tunnel client digest and approved time window in a private access
review. Keep that record owner-only. JAI records its digest so you can check
that the connection still matches the reviewed setup.

## 2. Prepare and check the workstation

Set `ORG_ID` and `TUNNEL_ID` to the organisation and tunnel IDs shown by
OpenAI. Set `RUN` to a new
directory with a short path, such as `$JAI_RUN/service`. Set `JAI_DIST` to
the directory containing the verified ZIP and its matching files. Set
`TUNNEL_KEY_FILE` and `ACCESS_REVIEW` to the files from the previous step.
Set `APPROVED_START_UTC` and `APPROVED_END_UTC` to the reviewed start and end
times. Use the UTC format `2026-12-17T17:00:00Z` with your actual date and time.
Use an end time within the next 24 hours.

```sh
sh read-only-chatgpt.sh prepare --run "$RUN" --distribution "$JAI_DIST" \
  --organization "$ORG_ID" --tunnel "$TUNNEL_ID" --credential-file "$TUNNEL_KEY_FILE" \
  --access-record "$ACCESS_REVIEW" --from "$APPROVED_START_UTC" --until "$APPROVED_END_UTC"
sh read-only-chatgpt.sh doctor --run "$RUN"
```

Preparation checks the ZIP against the matching JAI source and environment.
It creates the local catalogue, certificates, runtime record and service
settings. The doctor checks the resulting files and reports a
`boundary_sha256` digest. Compare the setup with your reviewed access
record and retain that digest for the start command. Both commands run
locally and leave the tunnel stopped.

The default database is empty. You can list workflows and look up deliverable
requirements with it. To check engagement and artifact reads with test data,
add `--fixture-snapshot "$SNAPSHOT" --fixture-snapshot-sha256 "$SNAPSHOT_SHA256"`
and `--tenant "$TENANT" --subject "$SUBJECT"` when preparing. Use a reviewed
synthetic snapshot and its approved digest. JAI restores a private copy for
the check. The prepared test database is for synthetic data.

## 3. Start the connection

Set `TUNNEL_CLIENT` and `CLIENT_SHA256` to the path and trusted digest of
the verified OpenAI binary. Use the reviewed doctor digest for
`BOUNDARY_SHA256`. This is the step that connects to OpenAI.

```sh
sh read-only-chatgpt.sh start --run "$RUN" --tunnel-client "$TUNNEL_CLIENT" \
  --client-sha256 "$CLIENT_SHA256" --boundary-sha256 "$BOUNDARY_SHA256"
```

JAI waits for the local service, verifies discovery over the protected local
connection and starts the tunnel. It prints the log directory and reports
when the tunnel is ready. Leave this terminal running while you use the
connection. Press Ctrl+C to stop both processes. JAI also stops them when
the window expires or the tunnel loses readiness.

## Import and connect in ChatGPT Work

1. In the reviewed workspace, open **Plugins → + → Add ZIP file** and upload
   the verified inner plugin ZIP. A managed workspace can require an administrator to
   use **Admin console → Plugins → Add → Upload plugin**.
2. Open **Plugins → + → Add custom MCP server**, choose **Tunnel** and select
   the reviewed tunnel. Choose **No authentication** only for the approved
   private single-operator setup. This setting applies to the app. The
   OpenAI tunnel credential and the local certificate checks still apply.
3. Copy the ChatGPT connection ID beginning `plugin_asdk_app_` from the URL
   after registration. Use
   that ID to prepare the private package mapping below. The Platform tunnel
   ID identifies the network connection and belongs in `prepare`.
4. [Prepare the private mapping](#prepare-and-apply-the-private-mapping).
   Then attach the registered connection to the imported package using the
   workspace's attachment control. If the control is missing, ask your
   administrator or OpenAI support.
5. In a new Work conversation, use test data and ask JAI to list its workflows.
   Information returned to ChatGPT follows the provider's data retention settings.

[OpenAI plugins](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)
· [OpenAI custom connections](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
· [OpenAI private plugin testing and mapping](https://developers.openai.com/plugins/deploy/connect-chatgpt).

### Prepare and apply the private mapping

Open a second terminal in the same extracted JAI directory and export the same paths for `JAI_PYTHON` and `RUN` again, for example
`export JAI_PYTHON=/path/to/python/bin/python RUN=/path/to/service`. Keep the
first terminal running. Set
`CHATGPT_CONNECTION_ID` to the ID you observed. Point
`WORKSPACE_RECORD` and `OWNER_RECORD` to your owner-only records identifying
the exact workspace and operator.

```sh
sh read-only-chatgpt.sh binding-records --run "$RUN" --connection "$CHATGPT_CONNECTION_ID" \
  --workspace-record "$WORKSPACE_RECORD" --owner-record "$OWNER_RECORD"
```

JAI saves two draft records and prints their digests. Review them against the
workspace, registration and approved scope before retaining the digests as
`REGISTRATION_SHA256` and `SCOPE_SHA256`. If known, you can record the
plan, workspace type and host version with `--plan`, `--workspace-type`
and `--host-version`. The records capture operator observations and scope.
Writing the files grants no approval.

```sh
sh read-only-chatgpt.sh bind --run "$RUN" \
  --registration-sha256 "$REGISTRATION_SHA256" --scope-sha256 "$SCOPE_SHA256"
```

JAI verifies those records against the exact ZIP and runtime and creates the
mapping in the private `private-binding/plugin` directory. When the
workspace supports the provider's Plugin Creator flow, use that mapping
with the real registered connection. Keep the mapping private. Use
`verify-binding` with the same arguments to recheck a saved mapping while
its records are current.

## Troubleshoot and maintain

| Symptom | What to check |
| --- | --- |
| The ZIP upload or attachment control is missing | Confirm the intended ChatGPT Work workspace and ask the workspace administrator about upload, creation and attachment permissions. |
| The tunnel cannot be selected | Confirm its Platform organisation, workspace association and the operator's Read + Use permission. |
| Doctor refuses the service | Check the approved time window, dependency versions, permissions and prepared files. If reviewed inputs changed, prepare a new deployment. |
| Start fails or stops | Check the private log directory printed by `start`. Check the tunnel client version and grant, provider connection and approved end time. If the local port is in use, pass `--port` with a free port when preparing a new deployment. |
| An engagement read is denied | Check that the selected snapshot contains the engagement and that the configured tenant and subject have access. |
| Binding is refused | Compare the workspace and ChatGPT connection ID with the current registration. Recheck the reviewed digests and deployment window. |

To suspend use, disconnect the plugin in ChatGPT Work and stop the supervisor.
When replacing a release or rotating credentials, keep the previous verified
archive and an authorised state backup, then prepare a new directory and review
the new scope. To remove the deployment, also remove the private ChatGPT
connection, revoke its restricted credential and retire the tunnel if it was
dedicated to this setup. Remove local files according to your retention rules.
[Update and uninstall JAI](../getting-started/update-uninstall.md).
