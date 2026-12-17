# Set up JAI with read-only access in ChatGPT Work

**Provider requirements checked:** 16 December 2026.

Use this guide if you operate a private JAI installation and want ChatGPT Work
to look up authorised information. Model Context Protocol (MCP) is a standard
way for ChatGPT to ask JAI for information. The setup uses OpenAI Secure MCP
Tunnel and is intended for one authorised operator. If you are still choosing
an option, see [Choose your JAI setup](deployment-options.md).

You can look up workflow and deliverable requirements. The workstation
setup also supports checking engagement and artifact reads with approved
synthetic data. Writes, specialist assignments and approvals are outside
the connection's scope.

You can run JAI on your own Linux workstation. Keep it running while you
use the connection in ChatGPT. The ZIP installs the ChatGPT plugin. The
private JAI service provides the data, and OpenAI Secure MCP Tunnel lets
ChatGPT reach it without exposing your workstation to inbound connections.
The service and tunnel client run together during your configured session.

## Check ChatGPT compatibility

Check the **exact workspace on ChatGPT web** and the provider's feature availability in your region before buying or changing a subscription. These are separate capabilities:

1. Discover and use a plugin permitted by the workspace and account.
2. Upload a private ZIP, or import a copy into an eligible personal workspace.
3. Create and use a custom MCP connection and select its tunnel.
4. Attach that connection to the imported package on the target surface.

An entry in the public directory establishes directory visibility. For private import and creation, look for **Plugins → + → Add ZIP file** and **Plugins → + → Add custom MCP server**, and have the workspace administrator confirm the applicable permissions. Managed ZIP upload can instead be an admin-console action. The creation control is **Create plugins with MCPs**. **Use plugins**, **Upload plugins** and authorization for the included app are separate. The current creation flow uses a per-server risk acknowledgement. Some workspaces still have legacy app-management controls. [OpenAI Plugins in ChatGPT](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt) · [OpenAI custom MCP server guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

| ChatGPT subscription | Private ZIP on the target workspace | Custom MCP creation on ChatGPT web | JAI evidence for this plan |
| --- | --- | --- | --- |
| Free | Account-dependent. OpenAI documents personal import where the control is available. | The provider's general custom MCP availability statement covers managed Business, Enterprise and Edu. Check the exact account for any additionally entitled flow. | Unknown for this tier. |
| Go | Account-dependent. Check for the personal import control. | Account-dependent. No general Go entitlement established by the custom MCP guide. | Unknown for this tier. |
| Plus | Account-dependent. Check for the personal import control. | Account-dependent. No general Plus entitlement established by the custom MCP guide. | Unknown for this tier. |
| Pro 100 | Account-dependent. Check for the personal import control. | Account-dependent. Pro feature or usage allowances do not establish this permission. | Unknown for this tier. |
| Pro 200 | Account-dependent. Check for the personal import control. | Account-dependent. Check the creation control and actual tunnel selector. | Unknown for this tier. |
| Pro 500 | Account-dependent. Check for the personal import control. | Account-dependent. Check the creation control and actual tunnel selector. | Unknown for this tier. |
| Business | Provider-documented managed upload for eligible owners or administrators when upload is available. | Provider-documented for workspace admins and owners, subject to policy. Tunnel access requires a separate Platform grant and association. | Provider-documented capabilities. JAI has no recorded qualification for this plan. |
| Enterprise | Provider-documented managed upload with applicable upload access or eligible administrator access. | Provider-documented for admins and owners. RBAC can delegate creation to selected members. Only admins and owners can publish for the workspace. | Provider-documented capabilities. JAI has no recorded qualification for this plan. |
| Edu | Provider-documented managed upload with applicable upload access or eligible administrator access. | Provider-documented for admins and owners. RBAC can delegate creation to selected members. Only admins and owners can publish for the workspace. | Provider-documented capabilities. JAI has no recorded qualification for this plan. |

OpenAI lists Pro 100, Pro 200 and Pro 500 as distinct current tiers. Product pricing and usage allowances describe the subscription and can vary by market. Check the actual account controls, workspace policies and entitlements. [ChatGPT plans and pricing](https://chatgpt.com/pricing/) · [OpenAI Pro tier comparison](https://help.openai.com/en/articles/9793128-about-chatgpt-pro-tiers) · [OpenAI Plugins in ChatGPT](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt) · [OpenAI custom MCP server guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

JAI has verified this private, single-operator deployment in ChatGPT Work.
Check your workspace's controls and OpenAI Platform permissions before setup. OpenAI documents managed upload and local desktop marketplace flows.
Compatibility of those flows with this deployment depends on the target
workspace and has not been independently established by JAI. The supported
deployment boundary is a private connection for one operator. Mobile
registration, a public or shared endpoint, public submission through the
tunnel and Anthropic MCP deployments are unsupported.
[OpenAI custom MCP server guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
· [OpenAI Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
· [OpenAI plugin packaging guide](https://developers.openai.com/plugins/build/plugins)

### Check Platform eligibility separately

- Select the intended **OpenAI Platform organization** and confirm that [Platform tunnel settings](https://platform.openai.com/settings/organization/tunnels) are available. An organization owner or RBAC administrator grants organization-level permissions. Ask for **Tunnels Read + Manage** to create or edit the tunnel, and **Tunnels Read + Use** for its runtime credential and the operator selecting it in ChatGPT. Project membership or a workspace admin role alone cannot establish the Platform grant.
- Associate the tunnel with the intended Platform organization and the exact ChatGPT workspace. A Personal organization and a managed workspace are separate contexts. Where an Enterprise/Edu association cannot be verified automatically, contact the OpenAI account team about the documented manual review process.
- Confirm who can find or use the tunnel from **every** associated organization or workspace and who can use the registered plugin. For this JAI mode, exactly one authorized operator can invoke it. Keep the plugin private. If access cannot be limited to that operator, stop. The existing JAI OAuth alternative follows a separate qualification path.
- Create a dedicated restricted runtime API key under the intended organization. Permit only the tunnel access required for polling and response posting. Keep inference permissions disabled. The key authenticates `tunnel-client` to OpenAI. Local mutual TLS authenticates the link from that client to JAI. ChatGPT's **No authentication** choice refers to the app-level setting.

OpenAI's tunnel guide defines the Platform roles and association procedure. It gives no general tunnel entitlement by ChatGPT subscription. Check that the selected organization exposes tunnel management and allows the required grants before deployment. [OpenAI Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) · [OpenAI custom MCP server guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

### Check costs before starting

| Area | Who pays and what to verify |
| --- | --- |
| ChatGPT subscription and usage | Free has no recurring subscription charge. Check the local billed rate for a paid personal subscription or the terms of a managed workspace. Confirm the included allowance and credit settings. Tool use may consume ChatGPT allowance. Disable paid credit top-ups or overage paths for an included-only test. |
| OpenAI API inference | API billing is separate. API credits, including linked promotional credits, are distinct from ChatGPT credits. This read-only procedure calls no model API directly. Leave paid API inference out of the deployment. |
| Tunnel control-plane credential | The restricted key is required to authenticate the tunnel client. Verify tunnel availability and commercial terms for your organization. A key, a selected subscription or a healthy tunnel provides no guarantee of cost-free usage. |
| User-owned infrastructure | Plan for the Linux host, storage, network egress, certificate lifecycle, monitoring, backups and administration. The cloud plugin import leaves the runtime on infrastructure you operate. |

[OpenAI ChatGPT billing and API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) · [ChatGPT plans and pricing](https://chatgpt.com/pricing/) · [OpenAI API pricing](https://openai.com/api/pricing/) · [OpenAI Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)

## Prepare the deployment

### 1. Install the dependencies with pip

Use the Linux workstation or private server that will run JAI. Download
and extract the matching universal JAI archive, then open a terminal in
the extracted directory. The runtime examples use Python 3.15. Install
Python with support for virtual environments and pip if needed.

```sh
umask 077
export JAI_ROOT="$PWD"
export JAI_RUN="$(mktemp -d "$HOME/jai-read-only.XXXXXXXX")"
python3.15 -m venv "$JAI_RUN/python"
export JAI_PYTHON="$JAI_RUN/python/bin/python"
"$JAI_PYTHON" -m pip install -r "$JAI_ROOT/.ai/setup/web/requirements-read-only.txt"
"$JAI_PYTHON" -m pip check
```

This installs the dependencies in the private JAI environment. The pinned
versions match the read-only package. If your organisation requires offline
installation, use its approved package files and the
[offline pip command](../operations/read-only-chatgpt-setup.md#offline-dependency-installation) instead.

### 2. Get the plugin ZIP

An offline export is useful when you already have the universal archive.
Run this in the same terminal to create the ZIP and its matching verification
files. The directory must be new.

```sh
export JAI_DIST="$JAI_RUN/distribution"
./install.sh --export-chatgpt-mcp-read-only "$JAI_DIST"
(cd "$JAI_DIST" && sha256sum -c SHA256SUMS)
```

For a published download, get the ZIP, sidecars and signed release manifest
from the same [JAI release](https://github.com/leogalambos/JAI/releases).
Get the distributor's Ed25519 public key from an authenticated maintainer
channel. From the download directory, verify the signature and check the
hash of the verification list.

```sh
openssl pkeyutl -verify -pubin -inkey /path/to/trusted-distributor-public.pem \
  -rawin -in RELEASE-MANIFEST.json -sigfile RELEASE-MANIFEST.json.sig
sha256sum SHA256SUMS
```

Compare the displayed digest to the `SHA256SUMS` entry in the signed
manifest. If it matches, run `sha256sum -c SHA256SUMS`. Set `JAI_DIST` to
the download directory. To check the ZIP and sidecars against the
corresponding JAI source, run:

```sh
sh "$JAI_ROOT/read-only-chatgpt.sh" verify-package --distribution "$JAI_DIST"
```

### 3. Start JAI and connect it in ChatGPT Work

1. [Configure the private JAI service](../operations/read-only-chatgpt-setup.md).
   JAI ships the commands to prepare, check and start the service and its
   tunnel. The guide explains when you need the ChatGPT and Platform controls.
2. [Import and connect the plugin in ChatGPT Work](../operations/read-only-chatgpt-setup.md#import-and-connect-in-chatgpt-work).
   Upload the ZIP, choose your private connection, and keep the service
   running while you use the plugin. If the connection option is missing,
   ask your workspace administrator to check your access.

[Stop, update or remove the deployment](../operations/read-only-chatgpt-setup.md#troubleshoot-and-maintain).
