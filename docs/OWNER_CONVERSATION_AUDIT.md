# Legacy owner conversation audit design

**Status: Retired for the public anonymous chat path.** This document describes the earlier owner-only transcript capture design. It is not the current behavior and must not be used as deployment guidance.

The public chat implementation does not write message text, assistant replies, or conversation history to the legacy owner transcript table. The Lambda role no longer has `dynamodb:PutItem` permission for that table. The table and its CloudFormation output are retained temporarily to avoid deleting historical records during the access-model change. Existing records remain subject to the table's configured TTL.

Do not re-enable transcript capture for anonymous visitors without a separate product-owner decision, explicit user disclosure/consent, data minimization, retention/deletion design, privacy review and security review. Operational metrics must remain content-free.
