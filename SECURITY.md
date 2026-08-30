# Security

## Report a vulnerability

Do not open a public issue for a vulnerability that could expose credentials or modify local files without authorization. Report it to the repository owner through a private GitHub security advisory.

## API key storage

The embedded chat requires an Anthropic API key. Selecting **Save** stores the key in Krita settings. Krita settings do not provide the protections of an operating-system credential manager.

Do not save an API key on a shared computer. Remove the saved key when it is no longer required. Revoke the key through the Anthropic console if it might have been exposed.

The key is sent only to the Anthropic Messages API. It is not sent through the local MCP server or TCP bridge.

## Local TCP bridge

The plugin listens on `127.0.0.1:52152`. It does not accept remote network connections. Other processes running under the local user can still connect to the port and request Krita operations.

Do not expose the bridge through port forwarding, a proxy, or a public bind address. The protocol does not provide authentication or encryption.

## File operations

Several tools can open, save, export, or close documents. Back up important files before using automated edits. Review file paths provided to an MCP client or embedded model.
