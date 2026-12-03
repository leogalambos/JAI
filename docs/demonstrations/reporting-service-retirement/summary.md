# Executive summary

The rehearsal supports switching verified consumers in a controlled change while deferring permanent retirement. Initially, C2 still used the legacy endpoint. Its route had to change before taking the old endpoint out of service. The rehearsal preserved the synthetic log, switched C2, checked both consumers during a temporary stop and restored C2's old route in a rollback.

| Finding | Disposition |
| --- | --- |
| C2 still depended on the legacy route | Blocked the initial gate. The replacement and rollback were verified against C2's lab route. |
| R1 needed preservation and validation | Both synthetic source events reconciled in the exercise archive. Records Management still needs a retention decision. |
| R2 was marked for later cache clearance | Preserved. Any destruction requires an approved disposition. |
| Legacy support still had a grant in the mock register | Identity and Access Management must reconcile ownership and close access under the approved change. |
| One fewer report listener was observed during the stop | The lab count went from two to one. Production costs and savings remain unmeasured. |

See the [retirement recommendation](decision.md) and [closure pack](product.md) for the next owners and required evidence.
