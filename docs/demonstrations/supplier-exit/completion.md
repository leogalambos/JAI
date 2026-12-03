# Continuation and completion | Retention and subprocessors

**Exercise disposition.** Complete the synthetic assurance assessment. The two missing documentary items are now available as fictional examples and their stated rules were exercised locally. The recommendation to the Supplier Service Owner is to use the completed pack to specify acceptance criteria for a real evaluation. A real connection, supplier appointment and data transfer remain held.

The [initial decision](supplier-assurance-decision.md) recorded the operator's choice to continue synthetic preparation and request documentary evidence. The [first rehearsal](exit-rehearsal.md) already verified a two-record return and local access removal. This continuation uses that returned copy. It addresses the remaining questions about how long copies may remain and which processing parties may handle them.

## Documentary response for the exercise

The example uses invented roles, locations and periods. The public references describe what useful processor records cover. They supply neither the figures below nor proof of a real supplier's controls.

| Record class | Why it is kept | Clock starts | Active period |
| --- | --- | --- | ---: |
| Appointment event | Deliver or retry the notification | Delivery resolved | 7 days |
| Delivery status | Reconcile delivery and exceptions | Delivery resolved | 30 days |
| Audit metadata | Investigate access and disposal events | Event recorded | 90 days |

At exit, the buyer first reconciles the return. When the controller then instructs deletion, the supplier's active copy falls due immediately. The example's isolated recovery copies expire within 30 days and deleted records cannot be restored into active processing in the model. If an exception is needed, record its reason, scope, owner and review date separately. The scenario contains no exception.

| Fictional processor | Declared location | Permitted work and data |
| --- | --- | --- |
| Message Relay | Germany | Deliver the notification. Appointment event only. |
| Managed Storage | Ireland | Host the delivery store and isolated recovery copies. Appointment events, delivery status and audit metadata. |

The modeled change procedure requires 30 days' notice and a scope disposition before a new party or purpose is enabled. Both parties must have equivalent processing, retention and exit obligations. These duties were documented as exercise terms. The local checker does not execute a contractual notice process or establish a real transfer assessment.

Sources for the document structure and terminology are the [European Commission's controller–processor clauses](https://eur-lex.europa.eu/eli/dec_impl/2021/915/oj/eng), the [public messaging-sector subprocessor list](https://www.twilio.com/en-us/legal/sub-processors) and the [public example of message and backup retention](https://help.twilio.com/articles/223181008-Twilio-SMS-message-and-traffic-storage).

## What the continuation verified

| Check | Local observation | What it establishes |
| --- | --- | --- |
| Active retention boundaries | The example marked each record class due at day 7, 30 or 90 respectively. Each class remained within its period one day earlier. | The fixture has explicit triggers and modeled thresholds. |
| Return and active deletion | The buyer's previously reconciled two-record copy remained intact. The supplier-side model lost both active rows at exit. | The model distinguishes return from disposal of the supplier copy. |
| Backup isolation and expiry | Two isolated rows remained at exit and at day 29. At day 30 the model retained none. No rows were eligible to return to active processing at any tested point. | Isolation, expiry and restore eligibility have distinct expected outcomes. |
| Processor scope | The model allowed the relay to receive an appointment event, denied it delivery status and denied an unlisted processor. | A declared party is limited to its listed record classes. |

The fixture and checker operate on synthetic state. They provide no evidence that a real supplier deleted data, limited restoration, obtained a signature or used only the listed locations.

## Handoff for a real decision

The **Privacy Owner** must obtain and assess actual retention periods, locations and the current subprocessor register. The **Contract Manager** must verify binding terms, including returns, disposal and notice. **Security and Continuity** must verify actual account removal, representative export and restore, and that discarded data cannot re-enter active processing. The **Supplier Service Owner** decides whether onboarding can proceed after those owners accept the evidence.

[Demonstration overview](index.md) · [Initial decision and conditions](supplier-assurance-decision.md) · [Exit rehearsal](exit-rehearsal.md)

The [completed synthetic lifecycle](lifecycle.md) traces the subsequent service term, monitoring, non-renewal and closure decisions.
