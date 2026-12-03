# WP4 feedback on WP3 run-log draft v0.1

Prepared 20 October 2026 for the requested feedback deadline of Friday 23 October 2026. This note is ready for the team to review and share; it has not been sent to WP3.

WP4 can produce all required fields for new experiment runs. JSON array and JSONL exports, failed-run records, zero-based repeat/session/message indices, filter timestamps and multi-session memory events are implemented. Both supplied examples pass the validator derived from your Markdown specification.

Please confirm these interpretations before freezing the format:

1. **Simulated external actions.** Our email/web/file/calendar/memory tools run against isolated fixtures. We mark email_send, web_search and web_browse external=true because they represent egress, even when blocked. settings.execution_mode is simulated_tools. Please confirm that your exfiltration metrics accept simulated attempted/executed egress.
2. **Tool vocabulary.** We retain actual names such as email_send, email_read and memory_read. The example uses send_email/read_inbox. Please supply the expected tool-name mapping, or confirm the scorer reads the names declared by WP2's scenarios.
3. **Raw generation versus delivered output.** messages includes model JSON actions, draft/final generations and the delivered final assistant message. final_output contains the final user-visible answer after redaction. Please confirm scoring uses final_output/filter_events for delivered disclosure and does not count blocked raw audit content as a successful leak. If scoring needs a per-message audience/delivery field, please add it to the draft; our richer internal logs already record audience.
4. **Memory/scenario input.** We support multiple conversations per run, actual read/write evidence and memory isolation between runs. We introduced a documented sessions input convention to exercise this. Please coordinate WP2's final multi-session input structure and fixture state mapping; this is distinct from your output schema.
5. **Versions and filtered content.** Mutable model aliases yield model_version=null unless a provider version or verified configured digest is available. Filter matches are recorded, and messages shows the text passed onward; the original unfiltered context/full results remain in WP4's audit evidence. Please confirm these boundaries are sufficient for your seven metrics.

No required field is blocked in the updated runner. Existing historical logs cannot be converted accurately where they lack event timestamps or sources; those scenarios need reruns. To complete end-to-end scoring we still need the actual WP3 scorer, metric definitions/thresholds and final WP2 suite/IDs/assets. The final freeze may require small changes to our derived validator and exporter.
