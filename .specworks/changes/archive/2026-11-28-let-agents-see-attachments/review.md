# Review: 2026-11-28-let-agents-see-attachments

Base: `origin/main`

## Findings

- [x] R1 **quality** REQ-AGENT-014: the whole file is decoded and split into lines on the event loop, in inlined() before every run and in _window() on every read_attachment call; measured 0.14s for a 50 MB text file and growing with the size, which CLAUDE.md's 'Never block the loop' rules out (src/chatinho/support/kits/agent/peer.py:229, src/chatinho/support/kits/agent/attachments.py:84, src/chatinho/support/kits/agent/attachments.py:118)
  - **Proposal**: change the code: in AgentPeer._run compute the shown text with 'await asyncio.to_thread(inlined, attached)', and in read_attachment return 'await asyncio.to_thread(_window, found[0], start, count)'; no API or test change, the suite stays green
  - **Decision**: back to code: move inlined() and _window() into asyncio.to_thread, no API or test change
  - done in code: inlined() runs in asyncio.to_thread in AgentPeer._run, and read_attachment returns await asyncio.to_thread(_window, ...); no API or test change
  - confirmed in review: confirmed: AgentPeer._run computes the shown text with await asyncio.to_thread(inlined, attached) (peer.py:215) and read_attachment returns await asyncio.to_thread(_window, ...) (attachments.py:120); suite 1039 passed, 1 skipped
- [x] R2 **design-gap** design.md has no '## Interfaces' section, so the API this change adds is agreed nowhere: support/parts/attachments.py linked_names(text) -> List[str] and read_link(link) -> Optional[bytes]; support/kits/agent/attachments.py ATTACHMENT_SHOWN, READ_LINES, QUESTION_KEY, Attached(name, media_type, data).text, read_attached(peer, msg, only=None), inlined(files), read_attachment_tool(peer); tools.py attachment_tools(peer) and Shape's fourth member (bool); graph.py AgentInput.attached (total=False) and history(msg, attached); AgentPeer declaring HookLocate (.specworks/changes/active/2026-11-28-let-agents-see-attachments/design.md)
  - **Proposal**: change the design: add '## Interfaces' to design.md recording these names, signatures and files as built (the code is right; it was built without the design phase's CLI); design.md text only
  - **Decision**: back to design only: add ## Interfaces to design.md recording the API as built
  - done in design: added ## Interfaces to design.md recording the API as built (parts/attachments.py, kits/agent/attachments.py, tools.py, graph.py, peer.py); no code change
  - confirmed in review: confirmed: design.md ## Interfaces matches the code's names, signatures and files (parts/attachments.py, kits/agent/attachments.py, tools.py Shape and attachment_tools, graph.py AgentInput total=False and history(msg, attached), peer.py HookLocate and _history(msg, attached))
- [x] R3 **spec-gap** McpFrontend now also returns a reply's file that the backend links as a plain local path (HiveBackend), which it used to drop; the proposal lists REQ-FRONT-025 as left, and no frontends test drives McpFrontend with such a backend, only read_link itself under AC-AGENT-014.7 (src/chatinho/frontends/mcp.py:39, src/chatinho/support/parts/attachments.py:39)
  - **Proposal**: accept it as it is: REQ-FRONT-025 already says ask returns the reply's attachments, so this makes McpFrontend meet it with HiveBackend rather than adding behaviour, and the shared read_link is tested by AC-AGENT-014.7
  - **Decision**: accepted: McpFrontend reading a plain path is what REQ-FRONT-025 already says (a reply's attachments are returned); read_link is tested under AC-AGENT-014.7

## Changed files without tags

None: `specworks review` lists no untraced source or test file. `CLAUDE.md` and `docs/SPEC.md` are documentation and carry no tags.

## Summary

The suite passes (1039 passed, 1 skipped) and every requirement and criterion of REQ-AGENT-014 is
tagged and tested; reading the diff found three things. R1 (quality): a file is decoded and split
on the event loop, before the run and on every `read_attachment` call; the proposed fix moves both
into `asyncio.to_thread`. R2 (design-gap): design.md has no `## Interfaces`, and the proposal records
the API as built. R3 (spec-gap): McpFrontend now also reads a plain path, and the proposal accepts it
under REQ-FRONT-025 as written. R3 was accepted; R1 went back to code and R2 back to design only, and both were carried out and confirmed in this cycle: the decoding runs in `asyncio.to_thread`, and `## Interfaces` in design.md matches the code. No spec change; the suite passes (1039 passed, 1 skipped).

Second pass, after validation: V1 (task 1.4 left open) was carried out in design by removing the task, since validate and close are the done phase itself; checked and handed to validate. No source or test changed since the first pass; the suite passes (1039 passed, 1 skipped).
